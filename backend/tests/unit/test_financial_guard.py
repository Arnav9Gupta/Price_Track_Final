from types import SimpleNamespace
from uuid import uuid4

from price_track.security.financial_guard import FinancialGuard


def test_redact_financial_preview_strips_cost_and_revenue():
    guard = FinancialGuard(None, SimpleNamespace(user_id=uuid4(), email='x@example.com'))
    redacted = guard.redact_financial_preview(
        {
            'provisional_total_cost': '100',
            'provisional_total_revenue': '200',
            'provisional_overall_cm_pct': '0.5',
            'blockers': [],
            'warnings': [],
            'lines': [],
            'regions': {},
        }
    )
    assert redacted is not None
    assert redacted['provisional_total_cost'] is None
    assert redacted['provisional_total_revenue'] is None


def test_redact_stored_result_strips_cost_cm_keeps_revenue():
    redacted = FinancialGuard.redact_stored_result(
        {
            'total_cost': '100',
            'total_revenue': '200',
            'cm_pct': '0.5',
            'projected_gm_pct': '0.3',
        },
    )
    assert redacted['total_cost'] is None
    assert redacted['cm_pct'] is None
    assert redacted['total_revenue'] == '200'