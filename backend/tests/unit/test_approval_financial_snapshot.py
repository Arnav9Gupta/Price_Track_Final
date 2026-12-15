"""Approval must use saved calculation GM over stale provisional capture."""
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from price_track.services.approval_financial_snapshot import resolve_approval_financial_snapshot
from price_track.services.snapshots import enrich_candidate_financial_from_saved_calculation, SnapshotCandidate
from datetime import datetime, timezone

SAVED_GM = '0.318162348113233933'
PROVISIONAL_TOTALS = {
    'provisional_total_revenue': '1859160',
    'provisional_total_cost': '1134604.60',
    'provisional_overall_cm_pct': '0.389721917425073689',
    'provisional_regions': {
        'Onshore': {'resource_cost': '1', 'revenue': '2'},
        'Offshore': {'resource_cost': '3', 'revenue': '4'},
    },
}


class _DraftSaved:
    def __init__(self, preview):
        self._preview = preview

    def resolve(self, case_id, draft_id, *, saved_revision, saved_at):
        return {
            'financial_preview': self._preview,
            'source': 'case_event',
            'available': True,
        }


def test_resolve_prefers_saved_gm_over_stale_provisional(monkeypatch):
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'rev-abc'
    version_id = str(uuid4())
    state = {'draft': {'saved_revision': revision, 'saved_at': datetime.now(timezone.utc)}}
    version_row = {
        'version_id': version_id,
        'captured_draft_revision': revision,
        'version_status': 'Provisional',
    }

    saved_preview = {**PROVISIONAL_TOTALS, 'actual_overall_gm_pct': SAVED_GM, 'project_vertical': 'TMT'}
    provisional_preview = {**PROVISIONAL_TOTALS, 'actual_overall_gm_pct': None}

    class Session:
        def scalar(self, sql, params=None):
            return __import__('json').dumps(provisional_preview)

    monkeypatch.setattr(
        'price_track.services.approval_financial_snapshot.DraftSavedCalculationService',
        lambda *a, **k: _DraftSaved(saved_preview),
    )
    monkeypatch.setattr(
        'price_track.services.approval_financial_snapshot.enrich_snapshot_actual_gm',
        lambda *a, **k: (a[4], []),
    )

    snapshot, source = resolve_approval_financial_snapshot(
        Session(),
        case_id,
        draft_id,
        state,
        version_row,
    )
    assert snapshot['actual_overall_gm_pct'] == SAVED_GM
    assert 'saved_calculation' in source or 'merged' in source


def test_enrich_candidate_merges_gm_when_provisional_missing():
    now = datetime.now(timezone.utc)
    candidate = SnapshotCandidate(
        case_id=str(uuid4()),
        source_draft_id=str(uuid4()),
        source_revision='r1',
        version_number=1,
        captured_at=now,
        captured_by=str(uuid4()),
        assumptions=(),
        resources=(),
        committed_costs=(),
        financial_preview={**PROVISIONAL_TOTALS, 'actual_overall_gm_pct': None},
        blockers=(),
    )
    state = {
        'draft': {
            'saved_revision': 'r1',
            'saved_at': now,
            'draft_id': candidate.source_draft_id,
        },
    }
    saved = {**PROVISIONAL_TOTALS, 'actual_overall_gm_pct': SAVED_GM}

    class Svc:
        def resolve(self, *a, **k):
            return {'financial_preview': saved, 'source': 'case_event'}

    class Session:
        pass

    import price_track.services.snapshots as snap_mod

    original = snap_mod.DraftSavedCalculationService
    snap_mod.DraftSavedCalculationService = lambda *a, **k: Svc()
    try:
        out = enrich_candidate_financial_from_saved_calculation(
            Session(),
            candidate.case_id,
            state,
            candidate,
        )
    finally:
        snap_mod.DraftSavedCalculationService = original

    preview = dict(out.financial_preview)
    assert preview['actual_overall_gm_pct'] == SAVED_GM