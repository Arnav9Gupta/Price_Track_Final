"""Append-only pt.case_event writes for auditable case activity."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text


def _events_ok(session) -> bool:
    probe = getattr(session, 'scalar', None)
    if not callable(probe):
        return False
    return bool(probe(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")))


def record_case_event(
    session,
    *,
    case_id: UUID,
    actor_user_id: UUID,
    event_type: str,
    details: dict | None = None,
    occurred_at: datetime | None = None,
) -> bool:
    if not _events_ok(session):
        return False
    ts = occurred_at or datetime.now(timezone.utc).replace(tzinfo=None)
    session.execute(
        text(
            '''
        INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
        VALUES (:eid, :cid, :actor, :etype, :details, :ts)
        '''
        ),
        {
            'eid': str(uuid4()),
            'cid': str(case_id),
            'actor': str(actor_user_id),
            'etype': event_type,
            'details': json.dumps(details or {}, default=str),
            'ts': ts,
        },
    )
    return True