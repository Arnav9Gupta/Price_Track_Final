"""Renewal review persistence via pt.case_event (draft COLA snapshot + CP review)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text

RENEWAL_DRAFT_COLA = 'RenewalDraftCola'
RENEWAL_COLA_REVIEWED = 'RenewalColaReviewed'


class RenewalReviewRepository:
    def __init__(self, session):
        self.session = session

    def events_ok(self) -> bool:
        return bool(self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")))

    def latest_event(self, case_id: UUID, event_type: str) -> dict | None:
        if not self.events_ok():
            return None
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) event_id, case_id, actor_user_id, event_type, details_json, occurred_at
            FROM pt.case_event
            WHERE case_id = :cid AND event_type = :etype
            ORDER BY occurred_at DESC, event_id DESC
            '''
            ),
            {'cid': str(case_id), 'etype': event_type},
        ).mappings().first()
        return dict(row) if row else None

    def insert_event(self, case_id: UUID, actor_id: UUID, event_type: str, details: dict) -> None:
        if not self.events_ok():
            return
        self.session.execute(
            text(
                '''
            INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
            VALUES (:eid, :cid, :actor, :etype, :details, :ts)
            '''
            ),
            {
                'eid': str(uuid4()),
                'cid': str(case_id),
                'actor': str(actor_id),
                'etype': event_type,
                'details': json.dumps(details, default=str),
                'ts': datetime.now(timezone.utc).replace(tzinfo=None),
            },
        )

    def optional_case_utilization(self, case_id: UUID) -> dict:
        """Read utilization fields when present on pt.pricing_case (dynamic columns)."""
        out = {
            'prior_sow_weekly_hours': None,
            'actual_weekly_hours': None,
            'contract_end_date': None,
        }
        if not self.session.scalar(text("SELECT OBJECT_ID(N'pt.pricing_case', N'U')")):
            return out
        cols: list[str] = []
        for col, key in (
            ('prior_sow_weekly_hours', 'prior_sow_weekly_hours'),
            ('actual_weekly_hours', 'actual_weekly_hours'),
            ('contract_end_date', 'contract_end_date'),
        ):
            if self.session.scalar(
                text(f"SELECT CASE WHEN COL_LENGTH(N'pt.pricing_case', N'{col}') IS NOT NULL THEN 1 ELSE 0 END"),
            ):
                cols.append(f'{col} AS {key}')
        if not cols:
            return out
        row = self.session.execute(
            text(f"SELECT {', '.join(cols)} FROM pt.pricing_case WHERE case_id = :cid"),
            {'cid': str(case_id)},
        ).mappings().first()
        if row:
            out.update({k: row.get(k) for k in out})
        return out

    def assigned_client_partner_user_id(self, case_id: UUID) -> UUID | None:
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) ca.user_id
            FROM pt.case_assignment AS ca
            WHERE ca.case_id = :cid AND ca.assignment_role = N'Client Partner'
            '''
            ),
            {'cid': str(case_id)},
        ).scalar()
        return UUID(str(row)) if row else None

    def assigned_tech_coe_user_id(self, case_id: UUID) -> UUID | None:
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) ca.user_id
            FROM pt.case_assignment AS ca
            WHERE ca.case_id = :cid AND ca.assignment_role = N'Tech COE'
            '''
            ),
            {'cid': str(case_id)},
        ).scalar()
        return UUID(str(row)) if row else None

    def assigned_bu_head_user_id(self, case_id: UUID) -> UUID | None:
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) ca.user_id
            FROM pt.case_assignment AS ca
            WHERE ca.case_id = :cid AND ca.assignment_role = N'BU Head'
            '''
            ),
            {'cid': str(case_id)},
        ).scalar()
        return UUID(str(row)) if row else None

    def user_id_for_email(self, email: str) -> UUID | None:
        row = self.session.scalar(
            text(
                '''
            SELECT TOP (1) id
            FROM dbo.auth_users
            WHERE LOWER(LTRIM(RTRIM(email))) = LOWER(LTRIM(RTRIM(:email)))
              AND status = N'active'
            '''
            ),
            {'email': email},
        )
        return UUID(str(row)) if row else None

    def working_version_number(self, case_id: UUID) -> int | None:
        query = text(
            '''
            SELECT TOP (1) version_number
            FROM pt.pricing_version
            WHERE case_id = :cid
            ORDER BY version_number DESC
            '''
        )
        if hasattr(self.session, 'scalar'):
            row = self.session.scalar(query, {'cid': str(case_id)})
        else:
            row = self.session.execute(query, {'cid': str(case_id)}).scalar()
        if row is None:
            return 1
        return int(row) + 1