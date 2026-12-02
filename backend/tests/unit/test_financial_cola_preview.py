from decimal import Decimal as D
from uuid import uuid4

from price_track.services.financial import preview_inputs


def row():
    return dict(
        draft_resource_id=uuid4(),
        delivery_side='Onshore',
        people=D('1'),
        months=D('1'),
        billability_pct=D('1'),
        effective_cost_rate=D('50'),
        effective_price_rate=D('100'),
        unused_capacity_covered=True,
        rate_currency='USD',
    )


def test_cola_before_discount_on_net_revenue():
    preview = preview_inputs(
        uuid4(),
        D('160'),
        [row()],
        saved_additional_cost=D('0'),
        saved_cost_items=0,
        is_renewal=True,
        cola_fraction=D('0.07'),
        discount_fraction=D('0.05'),
    )
    assert preview.provisional_base_revenue == D('16000')
    assert preview.provisional_net_revenue == D('16264')  # 16000 * 1.07 * 0.95


def test_quote_blockers_separate_from_calculation():
    preview = preview_inputs(uuid4(), D('160'), [row()], saved_additional_cost=D('0'), saved_cost_items=0)
    assert preview.provisional_total_cost is not None
    assert preview.quote_blockers
    assert not any('FIN-06' in b for b in preview.blockers)