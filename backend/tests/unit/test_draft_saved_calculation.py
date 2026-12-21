"""Draft Saved Calculation — event capture and revision metadata."""
import json
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from unittest.mock import patch

from price_track.schemas.financial import FinancialPreview
from price_track.services.draft_saved_calculation import DRAFT_REVISION_SAVED, DraftSavedCalculationService


class FakeSession:
    def __init__(self):
        self.events: list[dict] = []

    def scalar(self, sql):
        text = str(sql)
        if 'case_event' in text:
            return 1
        return None

    def execute(self, sql, params=None):
        text = str(sql)
        if 'INSERT INTO pt.case_event' in text:
            self.events.append(dict(params or {}))
            return SimpleNamespace(mappings=lambda: iter([]), first=lambda: None)
        if 'SELECT TOP (1) details_json' in text:
            rev = (params or {}).get('rev')

            def first():
                for event in reversed(self.events):
                    details = json.loads(event.get('details') or '{}')
                    if details.get('saved_revision') == rev:
                        return {'details_json': event.get('details'), 'occurred_at': event.get('ts')}
                return None

            return SimpleNamespace(mappings=lambda: iter([]), first=first)
        return SimpleNamespace(mappings=lambda: iter([]), first=lambda: None)


def test_capture_writes_draft_revision_saved_event():
    session = FakeSession()
    svc = DraftSavedCalculationService(session)
    case_id = uuid4()
    draft_id = uuid4()
    rev = 'a' * 64
    saved_at = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None)
    state = {
        'draft': {
            'hours_per_month': Decimal('160'),
            'bench_loading_pct': Decimal('0.05'),
            'discount_pct': Decimal('0'),
            'currency_code': 'USD',
            'calculation_revision': 'x',
        },
        'resources': [],
        'costs': [],
        'catalog': [],
    }
    preview = FinancialPreview(
        case_id=case_id,
        lines=[],
        regions={},
        blockers=[],
        warnings=[],
        provisional_total_revenue=Decimal('1000'),
    )
    with patch(
        'price_track.services.draft_saved_calculation.preview_for_persisted_state',
        return_value=preview,
    ):
        svc.capture_on_save(
            case_id,
            draft_id,
            state,
            saved_revision=rev,
            saved_at=saved_at,
            actor_id=uuid4(),
        )
    assert len(session.events) == 1
    assert session.events[0]['etype'] == DRAFT_REVISION_SAVED
    details = json.loads(session.events[0]['details'])
    assert details['saved_revision'] == rev


def test_preview_for_persisted_state_does_not_duplicate_provisional_blockers():
    from price_track.services.draft_saved_calculation import preview_for_persisted_state

    blocker = 'Offshore — Analytics Senior Analyst (3-5 yrs): Cost $/hr and Price $/hr are required.'
    preview = FinancialPreview(
        case_id=uuid4(),
        lines=[],
        regions={},
        blockers=[blocker],
        warnings=[],
    )

    with patch(
        'price_track.services.draft_saved_calculation.provisional',
        return_value=(preview, preview.blockers),
    ), patch(
        'price_track.services.financial._draft_context',
        return_value={'context_blockers': [], 'is_renewal': False},
    ):
        state = {'draft': {}, 'resources': [], 'costs': [], 'catalog': []}
        out = preview_for_persisted_state(None, uuid4(), uuid4(), state)
    assert out is not None
    assert out.blockers.count(blocker) == 1