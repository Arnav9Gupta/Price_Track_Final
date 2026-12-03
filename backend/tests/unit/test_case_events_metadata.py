"""Case activity read path enriches creation metadata without DB backfill."""
from unittest.mock import MagicMock
from uuid import uuid4

from price_track.services.case_events import CaseEventReadService


def test_list_adds_creation_metadata_when_events_missing():
    case_id = uuid4()
    created_by = uuid4()
    session = MagicMock()
    session.scalar.return_value = 1
    session.execute.return_value.mappings.return_value.all.return_value = []
    with __import__('unittest.mock', fromlist=['patch']).patch(
        'price_track.services.case_events.CaseRepository',
    ) as repo_cls:
        repo_cls.return_value.get.return_value = {
            'case_id': str(case_id),
            'created_at': '2026-01-01T00:00:00',
            'created_by': str(created_by),
        }
        rows = CaseEventReadService(session).list_for_case(case_id)
    types = {r['event_type'] for r in rows}
    assert 'PricingCaseCreated' in types
    assert 'InitialWorkingDraftCreated' in types
    assert all(r.get('synthetic_from_metadata') for r in rows if r['event_type'].startswith('Pricing') or 'Initial' in r['event_type'])