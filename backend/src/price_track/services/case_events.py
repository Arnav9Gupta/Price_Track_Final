"""Read pt.case_event rows for a pricing case (with synthetic creation metadata)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text

from price_track.repositories.cases import CaseRepository


class CaseEventReadService:
    def __init__(self, session):
        self.session = session

    def list_for_case(self, case_id: UUID) -> list[dict]:
        if not self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
            return self._synthetic_only(case_id)
        rows = self.session.execute(
            text(
                '''
            SELECT event_id, event_type, details_json, occurred_at, actor_user_id
            FROM pt.case_event
            WHERE case_id = :cid
            ORDER BY occurred_at ASC, event_id ASC
            '''
            ),
            {'cid': str(case_id)},
        ).mappings().all()
        out = [self._row_dict(r) for r in rows]
        if not any(r['event_type'] == 'PricingCaseCreated' for r in out):
            out = self._synthetic_only(case_id) + out
        return out

    def _row_dict(self, row) -> dict:
        details = row.get('details_json')
        try:
            parsed = json.loads(details) if details else {}
        except json.JSONDecodeError:
            parsed = {}
        return {
            'event_id': str(row.get('event_id')),
            'event_type': row.get('event_type'),
            'details_json': details,
            'details': parsed,
            'occurred_at': row.get('occurred_at').isoformat() if row.get('occurred_at') else None,
            'actor_user_id': str(row.get('actor_user_id')) if row.get('actor_user_id') else None,
            'synthetic_from_metadata': False,
        }

    def _synthetic_only(self, case_id: UUID) -> list[dict]:
        case = CaseRepository(self.session).get(case_id)
        if not case:
            return []
        created_at = case.get('created_at')
        ts = created_at.isoformat() if hasattr(created_at, 'isoformat') else str(created_at) if created_at else None
        actor = str(case.get('created_by')) if case.get('created_by') else None
        base = {
            'occurred_at': ts,
            'actor_user_id': actor,
            'synthetic_from_metadata': True,
        }
        return [
            {
                **base,
                'event_id': 'synthetic-created',
                'event_type': 'PricingCaseCreated',
                'details_json': '{}',
                'details': {},
            },
            {
                **base,
                'event_id': 'synthetic-draft',
                'event_type': 'InitialWorkingDraftCreated',
                'details_json': '{}',
                'details': {},
            },
        ]