"""scenario_result reads must include persisted calculated totals for API stored_result."""
from price_track.repositories.scenarios import CALCULATED_RESULT_COLUMNS, ASSUMPTIONS, FINANCIAL_SNAPSHOT_COLUMNS


def test_result_select_includes_calculated_totals():
    cols = list(ASSUMPTIONS) + list(CALCULATED_RESULT_COLUMNS) + list(FINANCIAL_SNAPSHOT_COLUMNS)
    for name in ('total_cost', 'total_revenue', 'cm_pct', 'projected_gm_pct'):
        assert name in cols