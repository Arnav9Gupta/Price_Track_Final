"""Renewal working-draft COLA snapshots (case_event) and immutable pt.version_cola capture."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from price_track.domain.cola_pct import display_percent_to_storage, interpret_stored_cola_pct
from price_track.domain.opportunity_rate_card import is_renewal_rate_card, map_salesforce_opportunity_type_to_rate_card
from price_track.repositories.cola_rules import ColaRuleRepository
from price_track.repositories.notifications import NotificationRepository
from price_track.repositories.renewal_review import RENEWAL_COLA_REVIEWED, RENEWAL_DRAFT_COLA, RenewalReviewRepository
from price_track.repositories.opportunities import OpportunityReader

SYSTEM_ACTOR = UUID('00000000-0000-0000-0000-000000000001')
_log = logging.getLogger('price_track.renewal_cola_snapshot')


def _json_version(details_json: str | None, key: str, default=None):
    try:
        payload = json.loads(details_json or '{}')
    except json.JSONDecodeError:
        return default
    return payload.get(key, default)


class RenewalColaSnapshotService:
    def __init__(self, session, *, opportunity_reader: OpportunityReader | None = None, actor_id: UUID | None = None):
        self.session = session
        self.cola = ColaRuleRepository(session)
        self.renewal = RenewalReviewRepository(session)
        self.notifications = NotificationRepository(session)
        self.opportunity_reader = opportunity_reader
        self.actor_id = actor_id or SYSTEM_ACTOR

    def working_version_number(self, case_id: UUID) -> int:
        return self.renewal.working_version_number(case_id) or 1

    def draft_snapshot(self, case_id: UUID, version_number: int) -> dict | None:
        if not self.renewal.events_ok():
            return None
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) event_id, details_json, occurred_at, actor_user_id
            FROM pt.case_event
            WHERE case_id = :cid AND event_type = :etype
              AND JSON_VALUE(details_json, '$.version_number') = :vn
            ORDER BY occurred_at DESC, event_id DESC
            '''
            ),
            {'cid': str(case_id), 'etype': RENEWAL_DRAFT_COLA, 'vn': str(version_number)},
        ).mappings().first()
        if not row:
            return None
        details = json.loads(row.get('details_json') or '{}')
        details['captured_at'] = details.get('captured_at') or (
            row['occurred_at'].isoformat() if row.get('occurred_at') else None
        )
        details['captured_by'] = details.get('captured_by') or str(row.get('actor_user_id') or '')
        return details

    def is_renewal_case(self, case_id: UUID) -> tuple[bool, dict | None]:
        row = self.session.execute(
            text('SELECT opportunity_id FROM pt.pricing_case WHERE case_id = :cid'),
            {'cid': str(case_id)},
        ).mappings().first()
        if not row or not self.opportunity_reader:
            return False, None
        opp_id = row.get('opportunity_id')
        if not opp_id:
            return False, None
        matches = self.opportunity_reader.list_by_opportunity_ids([str(opp_id)])
        opportunity = matches[0] if matches else None
        if not opportunity:
            return False, None
        rate_card, _, _ = map_salesforce_opportunity_type_to_rate_card(opportunity.get('opportunity_type'))
        return is_renewal_rate_card(rate_card), opportunity

    def resolve_fraction(self, case_id: UUID, version_number: int | None = None) -> Decimal | None:
        vn = version_number if version_number is not None else self.working_version_number(case_id)
        snap = self.draft_snapshot(case_id, vn)
        if snap is None:
            return None
        if 'cola_pct' not in snap:
            return None
        pct = snap.get('cola_pct')
        if pct is None:
            return None
        try:
            return display_percent_to_storage(Decimal(str(pct)))
        except (ValueError, ArithmeticError):
            return None

    def working_draft_editable(self, case_id: UUID) -> bool:
        row = self._scalar(
            'SELECT draft_status FROM pt.working_draft WHERE case_id = :cid',
            {'cid': str(case_id)},
        )
        return str(row or '').strip() == 'Editable'

    def _snapshot_defines_cola(self, snap: dict | None) -> bool:
        if not snap or 'cola_pct' not in snap:
            return False
        pct = snap.get('cola_pct')
        if pct is None:
            return False
        try:
            display_percent_to_storage(Decimal(str(pct)))
        except (ValueError, ArithmeticError):
            return False
        return True

    def capture_eligible_if_missing(
        self,
        case_id: UUID,
        *,
        notify_cp: bool = True,
        actor_id: UUID | None = None,
    ) -> str | None:
        if not self.renewal.events_ok():
            return 'pt.case_event table is unavailable'
        if not self.opportunity_reader:
            return 'opportunity catalog reader not configured'
        is_renewal, opportunity = self.is_renewal_case(case_id)
        if not is_renewal:
            return 'not a Renewal opportunity'
        if not self.working_draft_editable(case_id):
            return 'working draft is not Editable'
        vn = self.working_version_number(case_id)
        snap = self.draft_snapshot(case_id, vn)
        if self._snapshot_defines_cola(snap):
            return None
        wrote = self.capture_if_missing(case_id, notify_cp=notify_cp, actor_id=actor_id)
        snap = self.draft_snapshot(case_id, vn)
        if self._snapshot_defines_cola(snap):
            return None
        region = opportunity.get('region') if opportunity else None
        ref = self.cola.resolve_region_ref(region)
        if not ref:
            return f'opportunity region {region!r} does not map to pt.cola_rule.region_ref'
        rule = self.cola.active_rule(ref)
        if not rule or rule.get('cola_pct') is None:
            return f'no active COLA master for region_ref {ref!r}'
        _, _, invalid, reason = interpret_stored_cola_pct(rule.get('cola_pct'))
        if invalid:
            return f'active COLA master invalid: {reason}'
        if not wrote:
            return 'COLA snapshot insert did not persist (check transaction commit and pt.case_event permissions)'
        return 'working-draft COLA snapshot missing after capture attempt'

    def capture_if_missing(self, case_id: UUID, *, notify_cp: bool = True, actor_id: UUID | None = None) -> bool:
        """Idempotent per (case_id, working version_number). Returns True when a new snapshot row was written."""
        if not self.renewal.events_ok():
            return False
        is_renewal, opportunity = self.is_renewal_case(case_id)
        if not is_renewal:
            return False
        vn = self.working_version_number(case_id)
        if self._snapshot_defines_cola(self.draft_snapshot(case_id, vn)):
            return False
        actor = actor_id or self.actor_id
        region = opportunity.get('region') if opportunity else None
        ref = self.cola.resolve_region_ref(region)
        rule = self.cola.active_rule(ref) if ref else None
        display = None
        cola_rule_id = None
        effective_from = None
        pct_owner = 'Not configured'
        if rule and rule.get('cola_pct') is not None:
            display, _, invalid, _ = interpret_stored_cola_pct(rule.get('cola_pct'))
            if not invalid:
                cola_rule_id = str(rule.get('cola_rule_id')) if rule.get('cola_rule_id') else None
                effective_from = (
                    rule['effective_from'].isoformat() if rule.get('effective_from') else None
                )
                pct_owner = self._owner_label(rule.get('configured_by'))
        defined = display is not None
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.renewal.insert_event(
            case_id,
            actor,
            RENEWAL_DRAFT_COLA,
            {
                'version_number': vn,
                'draft_id': self._draft_id(case_id),
                'region': region,
                'region_ref': ref,
                'cola_pct': display,
                'mandatory_cola': True,
                'cola_rule_id': cola_rule_id,
                'pct_owner': pct_owner,
                'effective_from': effective_from,
                'captured_at': now.isoformat(),
                'review_status': 'Pending' if defined else 'Not requested',
            },
        )
        if defined and notify_cp:
            try:
                cp_uid = self.renewal.assigned_client_partner_user_id(case_id)
                if cp_uid and self.notifications.schema_ok():
                    self._notify_cp_auto(case_id, cp_uid, vn)
            except SQLAlchemyError as exc:
                _log.warning(
                    'renewal_cola_cp_notify_failed case_id=%s version=%s exc_type=%s message=%s',
                    case_id,
                    vn,
                    type(exc).__name__,
                    str(exc)[:240],
                )
        return True

    def _scalar(self, sql, params=None):
        if hasattr(self.session, 'scalar'):
            return self.session.scalar(text(sql) if isinstance(sql, str) else sql, params or {})
        result = self.session.execute(text(sql) if isinstance(sql, str) else sql, params or {})
        return result.scalar() if hasattr(result, 'scalar') else None

    def persist_version_cola(self, case_id: UUID, version_id: UUID, version_number: int) -> bool:
        try:
            if self._scalar("SELECT OBJECT_ID(N'pt.version_cola', N'U')") is None:
                return False
        except (AssertionError, AttributeError, TypeError):
            return False
        exists = self._scalar(
            'SELECT TOP (1) 1 FROM pt.version_cola WHERE version_id = :vid',
            {'vid': str(version_id)},
        )
        if exists:
            return False
        snap = self.draft_snapshot(case_id, version_number)
        if not snap or snap.get('cola_pct') is None:
            return False
        try:
            stored = display_percent_to_storage(Decimal(str(snap['cola_pct'])))
        except (ValueError, ArithmeticError):
            return False
        rule_effective = snap.get('effective_from')
        if rule_effective:
            try:
                rule_effective = datetime.fromisoformat(str(rule_effective)[:26])
            except ValueError:
                rule_effective = datetime.now(timezone.utc).replace(tzinfo=None)
        else:
            rule_effective = datetime.now(timezone.utc).replace(tzinfo=None)
        region_snapshot = (snap.get('region_ref') or snap.get('region') or '').strip() or '—'
        self.session.execute(
            text(
                '''
            INSERT INTO pt.version_cola (
                version_cola_id, version_id, cola_rule_id,
                region_snapshot, cola_pct, rule_effective_from, renewal_source_ref
            )
            VALUES (
                :id, :vid, :rule, :region, :pct, :eff, :src
            )
            '''
            ),
            {
                'id': str(uuid4()),
                'vid': str(version_id),
                'rule': snap.get('cola_rule_id'),
                'region': region_snapshot,
                'pct': stored,
                'eff': rule_effective,
                'src': f'case:{case_id}:v{version_number}',
            },
        )
        return True

    def initialize_region_after_master_save(self, region_ref: str, *, actor_id: UUID) -> dict:
        """Stamp missing working-draft COLA for renewal cases in this region (idempotent)."""
        if not self.opportunity_reader:
            return {'initialized': 0, 'case_ids': []}
        ref = region_ref.strip()
        cases = self.session.execute(
            text(
                '''
            SELECT case_id, opportunity_id
            FROM pt.pricing_case
            WHERE case_status NOT IN (N'Agreed')
            '''
            ),
        ).mappings().all()
        if not cases:
            return {'initialized': 0, 'case_ids': []}
        opp_ids = [str(r['opportunity_id']) for r in cases if r.get('opportunity_id')]
        opps = {str(o['opportunity_id']): o for o in self.opportunity_reader.list_by_opportunity_ids(opp_ids)}
        initialized: list[str] = []
        for row in cases:
            case_id = UUID(str(row['case_id']))
            opp = opps.get(str(row.get('opportunity_id')))
            if not opp:
                continue
            rate_card, _, _ = map_salesforce_opportunity_type_to_rate_card(opp.get('opportunity_type'))
            if not is_renewal_rate_card(rate_card):
                continue
            opp_region = self.cola.resolve_region_ref(opp.get('region'))
            if not opp_region or opp_region.lower() != ref.lower():
                continue
            if self.capture_if_missing(case_id, notify_cp=True, actor_id=actor_id):
                initialized.append(str(case_id))
        return {'initialized': len(initialized), 'case_ids': initialized}

    def review_status(self, case_id: UUID, version_number: int, snapshot_defined: bool) -> str:
        if not self.renewal.events_ok():
            return 'Not requested'
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) details_json
            FROM pt.case_event
            WHERE case_id = :cid AND event_type = :etype
              AND JSON_VALUE(details_json, '$.version_number') = :vn
            ORDER BY occurred_at DESC, event_id DESC
            '''
            ),
            {'cid': str(case_id), 'etype': RENEWAL_COLA_REVIEWED, 'vn': str(version_number)},
        ).scalar()
        if row:
            return 'Reviewed'
        if snapshot_defined:
            return 'Pending'
        return 'Not requested'

    def _draft_id(self, case_id: UUID) -> str | None:
        row = self.session.scalar(
            text('SELECT draft_id FROM pt.working_draft WHERE case_id = :cid'),
            {'cid': str(case_id)},
        )
        return str(row) if row else None

    def _owner_label(self, configured_by) -> str:
        if not configured_by:
            return 'Finance / Admin'
        if not self.session.scalar(text("SELECT OBJECT_ID(N'dbo.auth_users', N'U')")):
            return 'Finance / Admin'
        try:
            row = self.session.execute(
                text(
                    '''
                SELECT TOP (1) display_name, email
                FROM dbo.auth_users
                WHERE id = :uid AND status = N'active'
                '''
                ),
                {'uid': str(configured_by)},
            ).mappings().first()
        except SQLAlchemyError:
            return 'Finance / Admin'
        if not row:
            return 'Finance / Admin'
        name = (row.get('display_name') or row.get('email') or '').strip()
        return name or 'Finance / Admin'

    def _notify_cp_auto(self, case_id: UUID, cp_uid: UUID, version_number: int) -> None:
        dedupe_key = f'renewal-cola-auto::{case_id}::v{version_number}'
        _insert_deduped_notification(
            self.session,
            self.notifications,
            case_id=case_id,
            recipient_user_id=cp_uid,
            event_type='RenewalColaAutomatic',
            dedupe_key=dedupe_key,
            title='Regional COLA applied',
            body=f'Regional COLA is included automatically in V{version_number}. Please review.',
        )


def _insert_deduped_notification(
    session,
    notifications: NotificationRepository,
    *,
    case_id: UUID,
    recipient_user_id: UUID,
    event_type: str,
    dedupe_key: str,
    title: str,
    body: str,
    version_id: UUID | None = None,
) -> bool:
    del session, title, body
    if not notifications.schema_ok():
        return False
    event_id = notifications.insert_in_app(
        case_id=case_id,
        version_id=version_id,
        event_type=event_type,
        dedupe_key=dedupe_key,
        recipient_user_id=recipient_user_id,
    )
    return event_id is not None