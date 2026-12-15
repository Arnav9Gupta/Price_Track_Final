"""Submit-preview and pre-capture agree when saved JSON retains stale FIN-07 blockers."""
from decimal import Decimal
from uuid import uuid4

from price_track.services.financial_snapshot import (
    approval_submission_snapshot_readiness,
    financial_snapshot_readiness,
)

SNAPSHOT = {
    'provisional_total_revenue': '1859160',
    'provisional_total_cost': '1134604.60',
    'provisional_overall_cm_pct': '0.389721917425073689',
    'actual_overall_gm_pct': '0.318162348113233933',
    'provisional_regions': {
        'Onshore': {'resource_cost': '100', 'revenue': '200'},
        'Offshore': {'resource_cost': '50', 'revenue': '60'},
    },
    'blockers': ['FIN-07: no Vertical GM Master row for project vertical old'],
    'quote_blockers': [
        'FIN-12: non-USD FX and display rounding policy not established for official quote',
    ],
}


def test_approval_readiness_passes_with_quote_blockers_and_valid_gm():
    normalized, approval_blockers = approval_submission_snapshot_readiness(SNAPSHOT)
    _, legacy_blockers = financial_snapshot_readiness(SNAPSHOT)
    assert normalized is not None
    assert legacy_blockers == []
    assert approval_blockers == []
    assert SNAPSHOT['quote_blockers']
    assert Decimal(str(SNAPSHOT['actual_overall_gm_pct'])) > 0