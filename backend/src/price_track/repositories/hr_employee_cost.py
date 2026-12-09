"""HR employee cost requests via append-only pt.case_event (no pricing mutation)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text

HR_EMPLOYEE_COST_REQUEST = 'HrEmployeeCostRequest'


class HrEmployeeCostRepository:
    def __init__(self, session):
        self.session = session

    def events_ok(self) -> bool:
        return bool(self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")))

    def list_events(self, case_id: UUID, *, limit: int = 200) -> list[dict]:
        if not self.events_ok():
            return []
        rows = self.session.execute(
            text(
                '''
            SELECT event_id, details_json, occurred_at, actor_user_id
            FROM pt.case_event
            WHERE case_id = :cid AND event_type = :etype
            ORDER BY occurred_at ASC, event_id ASC
            '''
            ),
            {'cid': str(case_id), 'etype': HR_EMPLOYEE_COST_REQUEST},
        ).mappings().all()
        out: list[dict] = []
        for row in rows[:limit]:
            try:
                payload = json.loads(row.get('details_json') or '{}')
            except json.JSONDecodeError:
                continue
            payload['_event_id'] = str(row.get('event_id'))
            payload['_occurred_at'] = row.get('occurred_at')
            payload['_actor_user_id'] = str(row.get('actor_user_id')) if row.get('actor_user_id') else None
            out.append(payload)
        return out

    def insert_snapshot(self, case_id: UUID, actor_id: UUID, payload: dict) -> None:
        if not self.events_ok():
            return
        body = dict(payload)
        body['updated_at'] = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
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
                'etype': HR_EMPLOYEE_COST_REQUEST,
                'details': json.dumps(body, default=str),
                'ts': datetime.now(timezone.utc).replace(tzinfo=None),
            },
        )

    def user_display(self, user_id: UUID | str | None) -> str | None:
        if not user_id:
            return None
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) display_name, email
            FROM dbo.auth_users
            WHERE id = :uid AND status = N'active'
            '''
            ),
            {'uid': str(user_id)},
        ).mappings().first()
        if not row:
            return None
        return (row.get('display_name') or row.get('email') or '').strip() or None