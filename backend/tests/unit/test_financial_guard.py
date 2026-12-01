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
    assert 'Financial permission required' in redacted['blockers']