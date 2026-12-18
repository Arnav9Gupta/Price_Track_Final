"""Renewal review workspace — mandatory COLA, utilization, Client Partner acknowledgement."""
from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from price_track.domain.cola_pct import interpret_stored_cola_pct
from price_track.domain.opportunity_rate_card import is_renewal_rate_card, map_salesforce_opportunity_type_to_rate_card
from price_track.repositories.cola_rules import ColaRuleRepository
from price_track.repositories.renewal_review import RENEWAL_COLA_REVIEWED, RenewalReviewRepository
from price_track.repositories.opportunities import OpportunityReader
from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService, _insert_deduped_notification
from price_track.repositories.notifications import NotificationRepository
from price_track.services.resources import ResourceService

EVP_ORG_EMAIL = 'evp@example.com'
CEO_ORG_EMAIL = 'ceo@example.com'


def _calendar_shift_months(end: date, months_back: int) -> date:
    y, m, d = end.year, end.month, end.day
    m -= months_back
    while m < 1:
        m += 12
        y -= 1
    import calendar

    last = calendar.monthrange(y, m)[1]
    return date(y, m, min(d, last))


class RenewalReviewService:
    def __init__(self, session, principal, *, opportunity_reader=None):
        self.session = session
        self.principal = principal
        self.repo = RenewalReviewRepository(session)
        self.cola = ColaRuleRepository(session)
        self.notifications = NotificationRepository(session)
        self.opportunity_reader = opportunity_reader
        self.resources = ResourceService(session, principal)
        self.snapshots = RenewalColaSnapshotService(
            session,
            opportunity_reader=opportunity_reader,
            actor_id=principal.user_id,
        )

    def _scope(self, case_id: UUID) -> dict:
        return self.resources.scope(case_id)

    def _is_renewal(self, case_id: UUID) -> tuple[bool, dict | None]:
        row = self.session.execute(
            text('SELECT opportunity_id FROM pt.pricing_case WHERE case_id = :cid'),
            {'cid': str(case_id)},
        ).mappings().first()
        if not row:
            raise HTTPException(404, 'Pricing case not found')
        opp_id = row.get('opportunity_id')
        if not self.opportunity_reader or not opp_id:
            return False, None
        matches = self.opportunity_reader.list_by_opportunity_ids([str(opp_id)])
        opportunity = matches[0] if matches else None
        if not opportunity:
            return False, None
        rate_card, _, _ = map_salesforce_opportunity_type_to_rate_card(opportunity.get('opportunity_type'))
        return is_renewal_rate_card(rate_card), opportunity

    def _master_cola(self, region: str | None) -> dict:
        ref = self.cola.resolve_region_ref(region)
        rule = self.cola.active_rule(ref) if ref else None
        if not rule:
            return {
                'region_ref': ref,
                'cola_pct': None,
                'owner': 'Not configured',
                'effective_from': None,
                'cola_rule_id': None,
            }
        display, _, invalid, _ = interpret_stored_cola_pct(rule.get('cola_pct'))
        owner = self.snapshots._owner_label(rule.get('configured_by')) if rule else 'Not configured'
        return {
            'region_ref': ref,
            'cola_pct': display if not invalid else None,
            'owner': owner,
            'effective_from': rule.get('effective_from'),
            'cola_rule_id': str(rule.get('cola_rule_id')) if rule.get('cola_rule_id') else None,
        }

    def get_workspace(self, case_id: UUID) -> dict:
        self._scope(case_id)
        is_renewal, opportunity = self._is_renewal(case_id)
        if not is_renewal:
            raise HTTPException(404, 'Renewal review applies only to Renewal opportunities')
        if self.snapshots.working_draft_editable(case_id):
            self.snapshots.capture_eligible_if_missing(
                case_id,
                notify_cp=True,
                actor_id=self.principal.user_id,
            )
        version_number = self.snapshots.working_version_number(case_id)
        region = opportunity.get('region') if opportunity else None
        master = self._master_cola(region)
        snap = self.snapshots.draft_snapshot(case_id, version_number) or {}
        snap_pct = snap.get('cola_pct')
        defined = 'cola_pct' in snap and snap_pct is not None
        util = self.repo.optional_case_utilization(case_id)
        contract_end = util.get('contract_end_date')
        salesforce_close = opportunity.get('close_date') if opportunity else None
        bu_head_missing = self.repo.assigned_bu_head_user_id(case_id) is None
        return {
            'region': region,
            'master_cola_pct': master.get('cola_pct'),
            'master_owner': master.get('owner'),
            'master_effective_from': master.get('effective_from'),
            'version_cola_pct': snap_pct,
            'version_cola_owner': snap.get('pct_owner'),
            'version_cola_captured_at': snap.get('captured_at'),
            'version_number': version_number,
            'mandatory_cola': True,
            'client_partner_review': self.snapshots.review_status(case_id, version_number, defined),
            'contract_end_date': contract_end,
            'contract_end_date_only': contract_end,
            'salesforce_close_date': salesforce_close,
            'prior_sow_weekly_hours': util.get('prior_sow_weekly_hours'),
            'actual_weekly_hours': util.get('actual_weekly_hours'),
            'utilization_unavailable_reason': (
                None
                if util.get('prior_sow_weekly_hours') is not None and util.get('actual_weekly_hours') is not None
                else 'Prior SOW and resource-system weekly hours are not configured in PriceTrack_Dev'
            ),
            'can_mark_reviewed': self._can_mark_reviewed(case_id, version_number, defined),
            'bu_head_assignment_missing': bu_head_missing,
            'scheduler_status': 'activity_driven_only',
        }

    def ensure_working_draft_cola(self, case_id: UUID) -> dict:
        self._scope(case_id)
        is_renewal, _ = self._is_renewal(case_id)
        if not is_renewal:
            raise HTTPException(404, 'Renewal COLA capture applies only to Renewal opportunities')
        vn = self.snapshots.working_version_number(case_id)
        had_snapshot = self.snapshots._snapshot_defines_cola(self.snapshots.draft_snapshot(case_id, vn))
        stage = self.snapshots.capture_eligible_if_missing(
            case_id,
            notify_cp=True,
            actor_id=self.principal.user_id,
        )
        snap = self.snapshots.draft_snapshot(case_id, vn) or {}
        has_snapshot = self.snapshots._snapshot_defines_cola(snap)
        return {
            'created': has_snapshot and not had_snapshot,
            'capture_stage': stage,
            'version_number': vn,
            'version_cola_pct': snap.get('cola_pct'),
        }

    def _can_mark_reviewed(self, case_id: UUID, version_number: int, snapshot_defined: bool) -> bool:
        if not snapshot_defined:
            return False
        status = self.snapshots.review_status(case_id, version_number, snapshot_defined)
        if status != 'Pending':
            return False
        cp = self.repo.assigned_client_partner_user_id(case_id)
        return cp is not None and str(cp).lower() == str(self.principal.user_id).lower()

    def mark_reviewed(self, case_id: UUID) -> dict:
        self._scope(case_id)
        ws = self.get_workspace(case_id)
        if not ws.get('can_mark_reviewed'):
            raise HTTPException(403, 'Only the assigned Client Partner may mark COLA reviewed for the current version')
        version_number = int(ws['version_number'])
        self.repo.insert_event(
            case_id,
            self.principal.user_id,
            RENEWAL_COLA_REVIEWED,
            {
                'version_number': version_number,
                'reviewed_by': str(self.principal.user_id),
                'reviewed_at': datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
            },
        )
        tech_coe = self.repo.assigned_tech_coe_user_id(case_id)
        if tech_coe and self.notifications.schema_ok():
            _insert_deduped_notification(
                self.session,
                self.notifications,
                case_id=case_id,
                recipient_user_id=tech_coe,
                event_type='RenewalColaReviewed',
                dedupe_key=f'renewal-cola-reviewed::{case_id}::v{version_number}',
                title='Client Partner reviewed COLA',
                body=f'Client Partner marked regional COLA reviewed for V{version_number}.',
            )
        return {'client_partner_review': 'Reviewed', 'version_number': version_number}

    def evaluate_alerts(self, case_id: UUID) -> dict:
        """Evaluate renewal advance + utilization alerts on case activity (no background scheduler)."""
        self._scope(case_id)
        is_renewal, opportunity = self._is_renewal(case_id)
        if not is_renewal:
            return {'alerts_created': 0, 'scheduler_status': 'activity_driven_only'}
        util = self.repo.optional_case_utilization(case_id)
        contract_end = util.get('contract_end_date') or (opportunity.get('close_date') if opportunity else None)
        created = 0
        if contract_end and self.notifications.schema_ok():
            created += self._evaluate_renewal_advance(case_id, contract_end, opportunity)
        sow = util.get('prior_sow_weekly_hours')
        actual = util.get('actual_weekly_hours')
        if sow is not None and actual is not None and float(actual) > float(sow):
            tech_coe = self.repo.assigned_tech_coe_user_id(case_id)
            if tech_coe:
                gap = float(actual) - float(sow)
                extra = gap / 40
                key = f'utilization::{case_id}::{sow}::{actual}::{contract_end}'
                if _insert_deduped_notification(
                    self.session,
                    self.notifications,
                    case_id=case_id,
                    recipient_user_id=tech_coe,
                    event_type='RenewalUtilizationReview',
                    dedupe_key=key,
                    title='Utilization exceeds prior SOW',
                    body=(
                        f'Contracted {sow} h/week · actual {actual} h/week · '
                        f'+{gap} h/week ({extra} resource equivalent). Review additional resource requirements.'
                    ),
                ):
                    created += 1
        return {'alerts_created': created, 'scheduler_status': 'activity_driven_only'}

    def _advance_recipients(self, case_id: UUID) -> tuple[list[UUID], bool]:
        """Resolve Tech COE, Client Partner, BU Head, EVP, CEO (deduped). Returns (uids, bu_head_missing)."""
        ordered: list[UUID] = []
        seen: set[str] = set()
        bu_missing = False

        def add(uid: UUID | None) -> None:
            if not uid:
                return
            key = str(uid).lower()
            if key in seen:
                return
            seen.add(key)
            ordered.append(uid)

        add(self.repo.assigned_tech_coe_user_id(case_id))
        add(self.repo.assigned_client_partner_user_id(case_id))
        bu = self.repo.assigned_bu_head_user_id(case_id)
        if not bu:
            bu_missing = True
        add(bu)
        add(self.repo.user_id_for_email(EVP_ORG_EMAIL))
        add(self.repo.user_id_for_email(CEO_ORG_EMAIL))
        return ordered, bu_missing

    def _evaluate_renewal_advance(self, case_id: UUID, contract_end_raw, opportunity) -> int:
        try:
            end = contract_end_raw.date() if hasattr(contract_end_raw, 'date') else date.fromisoformat(str(contract_end_raw)[:10])
        except (TypeError, ValueError):
            return 0
        today = datetime.now(timezone.utc).date()
        if today > end:
            return 0
        in3 = today >= _calendar_shift_months(end, 3)
        in4 = today >= _calendar_shift_months(end, 4)
        lead = 3 if in3 else 4 if in4 else None
        if not lead:
            return 0
        recipients, _ = self._advance_recipients(case_id)
        opp_name = (opportunity or {}).get('name') or str(case_id)
        created = 0
        for uid in recipients:
            key = f'renewal-advance::{case_id}::{end.isoformat()}::{lead}::{uid}'
            if _insert_deduped_notification(
                self.session,
                self.notifications,
                case_id=case_id,
                recipient_user_id=uid,
                event_type='RenewalAdvanceAlert',
                dedupe_key=key,
                title=f'Renewal {lead}-month alert',
                body=f'{opp_name}: contract ends {end.isoformat()}. Review Regional COLA and utilization.',
            ):
                created += 1
        return created