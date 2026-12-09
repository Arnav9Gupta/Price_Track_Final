"""Authorized administration writes."""
from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException

from price_track.repositories.administration_writes import AdministrationWriteRepository
from price_track.repositories.financial_access import FinancialAccessRepository
from price_track.config import get_settings
from price_track.policies.local_dev_nine_personas import local_dev_persona_policy_active
from price_track.security.case_permissions import (
    BU_HEAD_ASSIGNMENT_ROLE,
    PRICING_ADMIN_WRITE,
    TECH_COE_ASSIGNMENT_ROLE,
)
from price_track.services.administration import AdministrationService


class AdministrationEditService(AdministrationService):
    def authorize_write(self) -> None:
        self.authorize()
        if self.access_control.user_has_permission(self.principal.user_id, PRICING_ADMIN_WRITE):
            return
        if self.repo.active_admin_role(self.principal.user_id):
            return
        raise HTTPException(403, 'Administration write access is not granted')

    def authorize_cola_master_write(self) -> None:
        """Regional COLA master: Admin permission or Admin role, plus EVP in local dev — not rate editors."""
        self.authorize()
        if self.access_control.user_has_permission(self.principal.user_id, PRICING_ADMIN_WRITE):
            return
        if self.repo.active_admin_role(self.principal.user_id):
            return
        email = (getattr(self.principal, 'email', None) or '').strip().lower()
        settings = get_settings()
        if local_dev_persona_policy_active(settings) and email == 'evp@example.com':
            return
        raise HTTPException(403, 'Regional COLA master configuration is restricted to Admin or EVP')

    def save_financial_permissions(self, updates: list[dict]) -> dict:
        self.authorize_write()
        fin = FinancialAccessRepository(self.session)
        actor = self.principal.actor_user_id or self.principal.user_id
        if any(str(item.get('user_id')) == str(actor) for item in updates):
            raise HTTPException(422, 'Cannot change your own financial permission through this endpoint')
        applied: list[dict] = []
        for item in updates:
            uid = UUID(str(item['user_id']))
            granted = bool(item['granted'])
            try:
                previous = fin.set_financial_view(uid, granted, actor)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            applied.append({'user_id': str(uid), 'previous': previous, 'granted': granted})
        return {'updated': applied}

    def save_assignments(self, rows: list[dict], *, confirm_pending: bool) -> dict:
        self.authorize_write()
        writer = AdministrationWriteRepository(self.session)
        tech_candidates = {str(r['id']) for r in writer.eligible_assignees('tech_coe')}
        bu_candidates = {str(r['id']) for r in writer.eligible_assignees('bu_head')}
        changes: list[dict] = []
        for row in rows:
            case_id = UUID(str(row['case_id']))
            if not confirm_pending and writer.case_has_pending_approval(case_id):
                raise HTTPException(
                    409,
                    {
                        'code': 'pending_approval',
                        'message': 'Case has pending approval; resubmit with confirm_pending=true',
                        'case_id': str(case_id),
                    },
                )
            if row.get('tech_coe_user_id'):
                uid = UUID(str(row['tech_coe_user_id']))
                if str(uid) not in tech_candidates:
                    raise HTTPException(422, 'Tech COE assignee is not eligible')
                result = writer.upsert_case_assignment(
                    case_id, TECH_COE_ASSIGNMENT_ROLE, uid, self.principal.user_id
                )
                if result['changed']:
                    changes.append({'case_id': str(case_id), 'role': TECH_COE_ASSIGNMENT_ROLE, **result})
            if row.get('bu_head_user_id'):
                uid = UUID(str(row['bu_head_user_id']))
                if str(uid) not in bu_candidates:
                    raise HTTPException(422, 'BU Head assignee is not eligible')
                result = writer.upsert_case_assignment(
                    case_id, BU_HEAD_ASSIGNMENT_ROLE, uid, self.principal.user_id
                )
                if result['changed']:
                    changes.append({'case_id': str(case_id), 'role': BU_HEAD_ASSIGNMENT_ROLE, **result})
        return {'changes': changes}

    def save_master_rates(self, delivery_side: str, rates: list[dict]) -> dict:
        from price_track.security.financial_guard import FinancialGuard

        self.authorize_write()
        FinancialGuard(self.session, self.principal).require_view_costs_for_write()
        writer = AdministrationWriteRepository(self.session)
        actor = self.principal.user_id
        updated: list[dict] = []
        for row in rates:
            cost = writer.parse_rate(row.get('cost_per_hour'))
            price = writer.parse_rate(row.get('price_per_hour'))
            delta = writer.upsert_master_rate(
                delivery_side=delivery_side,
                category=str(row['category']),
                role=str(row['role']),
                experience=str(row['experience']),
                cost_per_hour=cost,
                price_per_hour=price,
                actor_id=actor,
            )
            if (
                delta['previous_cost_per_hour'] != delta['new_cost_per_hour']
                or delta.get('previous_price_per_hour') != delta.get('new_price_per_hour')
            ):
                updated.append({**row, **delta, 'delivery_side': delivery_side})
        return {'updated_count': len(updated), 'updated': updated}

    def save_vertical_gm_ratios(self, rows: list[dict]) -> dict:
        from decimal import Decimal

        from price_track.repositories.vertical_gm import VerticalGmRepository

        self.authorize_write()
        repo = VerticalGmRepository(self.session)
        if not repo.table_ok():
            raise HTTPException(503, 'pt.vertical_gm_ratio is not available')
        actor = self.principal.user_id
        updated: list[dict] = []
        for row in rows:
            try:
                on = Decimal(str(row['onshore_gm_ratio']))
                off = Decimal(str(row['offshore_gm_ratio']))
                overall = Decimal(str(row['overall_gm_ratio']))
            except (KeyError, ValueError) as exc:
                raise HTTPException(422, 'Invalid GM ratio values') from exc
            try:
                delta = repo.upsert_ratios(
                    str(row['project_vertical']),
                    onshore=on,
                    offshore=off,
                    overall=overall,
                    actor_id=actor,
                )
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            updated.append(delta)
        return {'updated': updated}

    def save_cola_rules(self, rules: list[dict], *, opportunity_reader=None) -> dict:
        from decimal import Decimal
        from uuid import UUID

        from price_track.repositories.cola_rules import ColaRuleRepository
        from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

        self.authorize_cola_master_write()
        if not ColaRuleRepository(self.session).schema_ok():
            raise HTTPException(503, 'pt.cola_rule schema is not compatible with administration COLA editing')
        writer = AdministrationWriteRepository(self.session)
        actor = self.principal.user_id
        updated = []
        regions_touched: list[str] = []
        for row in rules:
            pct = Decimal(str(row['cola_pct']))
            expected = row.get('expected_cola_rule_id')
            try:
                delta = writer.upsert_cola_rule(
                    str(row['region']),
                    pct,
                    actor,
                    expected_cola_rule_id=UUID(str(expected)) if expected else None,
                )
            except ValueError as exc:
                msg = str(exc)
                status = 409 if 'reload' in msg.lower() or 'overlap' in msg.lower() else 422
                raise HTTPException(status, msg) from exc
            if delta.get('changed'):
                regions_touched.append(str(row['region']))
            updated.append({**row, **delta})
        initialized_total = 0
        if opportunity_reader is not None:
            snap = RenewalColaSnapshotService(
                self.session,
                opportunity_reader=opportunity_reader,
                actor_id=actor,
            )
            for region in dict.fromkeys(str(row['region']) for row in rules):
                result = snap.initialize_region_after_master_save(region, actor_id=actor)
                initialized_total += int(result.get('initialized') or 0)
        return {'updated': updated, 'draft_cola_initialized': initialized_total}