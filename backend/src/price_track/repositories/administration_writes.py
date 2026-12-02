"""Authorized administration mutations (PriceTrack_Dev)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from sqlalchemy import text

from price_track.security.case_permissions import BU_HEAD_ASSIGNMENT_ROLE, TECH_COE_ASSIGNMENT_ROLE

LIVE_CATEGORIES = ('Analytics', 'Data Engineering', 'BI', 'AIML')
LIVE_ROLES = ('Analyst', 'Senior Analyst', 'Lead Analyst')
LIVE_EXPERIENCE = ('0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs')
DELIVERY_SIDES = ('Onshore', 'Offshore')
COLA_REGIONS = ('India', 'US', 'LatAm')


class AdministrationWriteRepository:
    def __init__(self, session):
        self.session = session

    def eligible_assignees(self, persona_role: str) -> list[dict]:
        rows = self.session.execute(
            text(
                '''
            SELECT u.id, u.display_name, u.email
            FROM dbo.auth_users AS u
            INNER JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.is_active = 1
            WHERE u.status = N'active' AND ur.role = :role
            ORDER BY u.display_name
            '''
            ),
            {'role': persona_role},
        ).mappings()
        return [dict(r) for r in rows]

    def case_has_pending_approval(self, case_id: UUID) -> bool:
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.approval_request', N'U')")) is None:
            return False
        count = self.session.execute(
            text(
                '''
            SELECT COUNT_BIG(*) FROM pt.approval_request AS r
            INNER JOIN pt.pricing_version AS v ON v.version_id = r.version_id
            WHERE v.case_id = :cid AND r.status = N'Pending'
            '''
            ),
            {'cid': str(case_id)},
        ).scalar_one()
        return int(count) > 0

    def upsert_case_assignment(
        self,
        case_id: UUID,
        assignment_role: str,
        user_id: UUID,
        actor_id: UUID,
    ) -> dict:
        role = assignment_role.strip()
        existing = [
            dict(r)
            for r in self.session.execute(
                text(
                    '''
                SELECT assignment_id, user_id
                FROM pt.case_assignment
                WHERE case_id = :cid AND assignment_role = :role
                '''
                ),
                {'cid': str(case_id), 'role': role},
            ).mappings()
        ]
        if len(existing) > 1:
            raise ValueError(f'Multiple {role} rows exist for case; resolve in SQL first')
        previous_user = str(existing[0]['user_id']) if existing else None
        if previous_user == str(user_id):
            return {'previous_user_id': previous_user, 'changed': False}
        if existing:
            self.session.execute(
                text(
                    '''
                UPDATE pt.case_assignment
                SET user_id = :uid, assigned_at = SYSUTCDATETIME()
                WHERE assignment_id = :aid
                '''
                ),
                {'uid': str(user_id), 'aid': str(existing[0]['assignment_id'])},
            )
        else:
            self.session.execute(
                text(
                    '''
                INSERT INTO pt.case_assignment (
                    assignment_id, case_id, user_id, assignment_role, assigned_at
                )
                VALUES (:aid, :cid, :uid, :role, SYSUTCDATETIME())
                '''
                ),
                {
                    'aid': str(uuid4()),
                    'cid': str(case_id),
                    'uid': str(user_id),
                    'role': role,
                },
            )
        self._audit_case(
            case_id,
            actor_id,
            'AdminAssignmentChanged',
            {
                'assignment_role': role,
                'previous_user_id': previous_user,
                'new_user_id': str(user_id),
            },
        )
        return {'previous_user_id': previous_user, 'changed': True}

    def _audit_case(self, case_id: UUID, actor_id: UUID, event_type: str, payload: dict) -> None:
        import json

        self.session.execute(
            text(
                '''
            INSERT INTO pt.case_event (
                event_id, case_id, actor_user_id, event_type, details_json, occurred_at
            )
            VALUES (:eid, :cid, :actor, :etype, :details, SYSUTCDATETIME())
            '''
            ),
            {
                'eid': str(uuid4()),
                'cid': str(case_id),
                'actor': str(actor_id),
                'etype': event_type,
                'details': json.dumps(payload),
            },
        )

    def upsert_master_rate(
        self,
        *,
        delivery_side: str,
        category: str,
        role: str,
        experience: str,
        cost_per_hour: Decimal | None,
        price_per_hour: Decimal | None = None,
        actor_id: UUID,
    ) -> dict:
        side = delivery_side.strip()
        if side not in DELIVERY_SIDES:
            raise ValueError('Invalid delivery side')
        if category not in LIVE_CATEGORIES or role not in LIVE_ROLES or experience not in LIVE_EXPERIENCE:
            raise ValueError('Invalid master key')
        if cost_per_hour is not None and cost_per_hour < 0:
            raise ValueError('Cost must be nonnegative')
        if price_per_hour is not None and price_per_hour < 0:
            raise ValueError('Price must be nonnegative')
        has_price = self.session.scalar(
            text(
                "SELECT CASE WHEN COL_LENGTH(OBJECT_ID(N'pt.master_cost_rate'), N'price_per_hour') IS NOT NULL THEN 1 ELSE 0 END"
            ),
        )
        row = self.session.execute(
            text(
                '''
            SELECT master_cost_rate_id, cost_per_hour, price_per_hour
            FROM pt.master_cost_rate
            WHERE delivery_side = :side AND category_snapshot = :cat
              AND role_ref = :role AND experience_snapshot = :exp
            '''
            ),
            {
                'side': side,
                'cat': category,
                'role': role,
                'exp': experience,
            },
        ).mappings().first()
        previous_cost = str(row['cost_per_hour']) if row and row.get('cost_per_hour') is not None else None
        previous_price = (
            str(row['price_per_hour']) if row and row.get('price_per_hour') is not None else None
        )
        new_cost = str(cost_per_hour) if cost_per_hour is not None else None
        new_price = str(price_per_hour) if price_per_hour is not None else None
        if row:
            sets = ['cost_per_hour = :cost', 'updated_at = SYSUTCDATETIME()', 'updated_by = :actor']
            params = {'cost': cost_per_hour, 'actor': str(actor_id), 'id': str(row['master_cost_rate_id'])}
            if has_price:
                sets.append('price_per_hour = :price')
                params['price'] = price_per_hour
            self.session.execute(
                text(f"UPDATE pt.master_cost_rate SET {', '.join(sets)} WHERE master_cost_rate_id = :id"),
                params,
            )
        else:
            if has_price:
                self.session.execute(
                    text(
                        '''
                INSERT INTO pt.master_cost_rate (
                    master_cost_rate_id, delivery_side, category_snapshot, role_ref,
                    experience_snapshot, cost_per_hour, price_per_hour, updated_at, updated_by
                )
                VALUES (NEWID(), :side, :cat, :role, :exp, :cost, :price, SYSUTCDATETIME(), :actor)
                '''
                    ),
                    {
                        'side': side,
                        'cat': category,
                        'role': role,
                        'exp': experience,
                        'cost': cost_per_hour,
                        'price': price_per_hour,
                        'actor': str(actor_id),
                    },
                )
            else:
                self.session.execute(
                    text(
                        '''
                INSERT INTO pt.master_cost_rate (
                    master_cost_rate_id, delivery_side, category_snapshot, role_ref,
                    experience_snapshot, cost_per_hour, updated_at, updated_by
                )
                VALUES (NEWID(), :side, :cat, :role, :exp, :cost, SYSUTCDATETIME(), :actor)
                '''
                    ),
                    {
                        'side': side,
                        'cat': category,
                        'role': role,
                        'exp': experience,
                        'cost': cost_per_hour,
                        'actor': str(actor_id),
                    },
                )
        return {
            'previous_cost_per_hour': previous_cost,
            'new_cost_per_hour': new_cost,
            'previous_price_per_hour': previous_price,
            'new_price_per_hour': new_price,
        }

    def upsert_cola_rule(
        self,
        region_ref: str,
        cola_pct: Decimal,
        actor_id: UUID,
        *,
        expected_cola_rule_id: UUID | None = None,
    ) -> dict:
        from price_track.repositories.cola_rules import ColaRuleRepository

        return ColaRuleRepository(self.session).save_active_pct(
            region_ref,
            cola_pct,
            actor_id,
            expected_cola_rule_id=expected_cola_rule_id,
        )

    @staticmethod
    def parse_rate(value) -> Decimal | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        try:
            dec = Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError('Invalid numeric rate') from exc
        if dec.as_tuple().exponent < -6:
            raise ValueError('Too many decimal places for rate')
        return dec