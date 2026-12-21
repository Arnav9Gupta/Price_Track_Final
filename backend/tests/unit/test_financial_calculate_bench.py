from decimal import Decimal

from price_track.schemas.financial import FinancialCalculateRequest
from price_track.services.financial import preview_inputs
from uuid import uuid4


def test_financial_calculate_request_accepts_staged_bench():
    body = FinancialCalculateRequest(resources=[], bench_loading_pct=Decimal('0.05'))
    assert body.bench_loading_pct == Decimal('0.05')


def test_preview_uses_request_bench_not_client_mix():
    rows = [
        {
            'draft_resource_id': uuid4(),
            'delivery_side': 'Onshore',
            'people': Decimal('1'),
            'months': Decimal('1'),
            'billability_pct': Decimal('1'),
            'effective_cost_rate': Decimal('10'),
            'effective_price_rate': Decimal('20'),
            'unused_capacity_covered': True,
            'rate_currency': 'USD',
        }
    ]
    five = preview_inputs(
        uuid4(),
        Decimal('160'),
        rows,
        bench_loading_pct=Decimal('0.05'),
        saved_additional_cost=Decimal('0'),
        saved_cost_items=0,
    )
    ten = preview_inputs(
        uuid4(),
        Decimal('160'),
        rows,
        bench_loading_pct=Decimal('0.10'),
        saved_additional_cost=Decimal('0'),
        saved_cost_items=0,
    )
    assert five.provisional_total_cost is not None
    assert ten.provisional_total_cost is not None
    assert ten.provisional_total_cost > five.provisional_total_cost
