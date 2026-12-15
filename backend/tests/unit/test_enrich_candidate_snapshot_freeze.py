"""enrich_candidate_financial_from_saved_calculation uses real freeze on saved JSON shapes."""
from datetime import datetime, timezone
from decimal import Decimal
from types import MappingProxyType
from uuid import uuid4

from price_track.services.snapshots import (
    SnapshotCandidate,
    enrich_candidate_financial_from_saved_calculation,
    freeze,
)

GM = 0.318162348113233933


def test_enrich_freezes_saved_case_event_floats_without_error():
    case_id = uuid4()
    draft_id = uuid4()
    now = datetime.now(timezone.utc)
    candidate = SnapshotCandidate(
        case_id=str(case_id),
        source_draft_id=str(draft_id),
        source_revision='rev',
        version_number=1,
        captured_at=now,
        captured_by=str(uuid4()),
        assumptions=freeze({'hours_per_month': Decimal('160')}),
        resources=(),
        committed_costs=(),
        financial_preview=freeze(
            {
                'provisional_total_revenue': '1859160',
                'provisional_total_cost': '1134604.60',
                'provisional_regions': {
                    'Onshore': {'resource_cost': '1', 'revenue': '2'},
                    'Offshore': {'resource_cost': '3', 'revenue': '4'},
                },
            },
        ),
        blockers=(),
    )
    state = {'draft': {'draft_id': str(draft_id), 'saved_revision': 'rev', 'saved_at': now}}
    saved_preview = {
        'provisional_total_revenue': '1859160',
        'provisional_total_cost': '1134604.60',
        'provisional_overall_cm_pct': 0.389721917425073689,
        'actual_overall_gm_pct': GM,
        'provisional_regions': {
            'Onshore': {'resource_cost': 100.0, 'revenue': 200.0},
            'Offshore': {'resource_cost': 50.0, 'revenue': 60.0},
        },
        'quote_blockers': ['FIN-12: non-USD FX and display rounding policy not established for official quote'],
    }

    class Svc:
        def resolve(self, *args, **kwargs):
            return {'financial_preview': saved_preview, 'source': 'case_event'}

    class Session:
        pass

    import price_track.services.snapshots as snap_mod

    original = snap_mod.DraftSavedCalculationService
    snap_mod.DraftSavedCalculationService = lambda *a, **k: Svc()
    try:
        out = enrich_candidate_financial_from_saved_calculation(
            Session(),
            case_id,
            state,
            candidate,
        )
    finally:
        snap_mod.DraftSavedCalculationService = original

    assert isinstance(out.financial_preview, MappingProxyType)
    assert out.financial_preview['actual_overall_gm_pct'] == Decimal(str(GM))