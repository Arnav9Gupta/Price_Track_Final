from decimal import Decimal as D
from uuid import uuid4
from price_track.services.financial import preview_inputs


def row(side='Onshore', covered=True, currency='USD', price=D('100')):
    return dict(draft_resource_id=uuid4(), delivery_side=side, people=D('1'),
                months=D('1'), billability_pct=D('.8'),
                effective_cost_rate=D('50'), effective_price_rate=price,
                unused_capacity_covered=covered, rate_currency=currency)


def test_regional_resource_totals_are_provisional():
    r = preview_inputs(uuid4(), D('160'), [row(), row('Offshore', False)])
    assert r.status == 'blocked'
    assert r.provisional_regions['Onshore']['resource_cost'] == D('6400')
    assert r.provisional_regions['Offshore']['resource_cost'] == D('6400')
    assert r.provisional_regions['Onshore']['revenue'] == D('12800')
    assert r.provisional_bench_base_cost == D('640')
    assert r.provisional_chargeable_unused_cost == D('1600')
    assert r.provisional_bench_cost == D('2240')
    assert r.total_cost is None and r.total_revenue is None
    assert r.provisional_total_revenue == D('25600')
    assert r.projected_onshore_gm_pct == D('0.35')


def test_missing_rate_does_not_expose_partial_totals():
    x = row(); x['effective_cost_rate'] = None
    r = preview_inputs(uuid4(), D('160'), [row(), x])
    assert r.provisional_regions is None
    assert r.provisional_bench_cost is None
    assert any(
        'Missing effective rates' in b or 'Cost $/hr and Price $/hr are required' in b for b in r.blockers
    )


def test_missing_fx_blocks_provisional_totals():
    r = preview_inputs(uuid4(), D('160'), [row(currency='INR')])
    assert r.provisional_regions is None
    assert any('FX' in b for b in r.blockers)


def test_no_resources_is_blocked():
    r = preview_inputs(uuid4(), D('160'), [])
    assert r.provisional_regions is None and r.total_cost is None


def test_unknown_currency_is_not_assumed_usd():
    x = row(); x['rate_currency'] = None
    r = preview_inputs(uuid4(), D('160'), [x])
    assert r.provisional_regions is None
    assert any('FX' in b for b in r.blockers)


def test_missing_coverage_does_not_guess():
    x = row(); del x['unused_capacity_covered']
    r = preview_inputs(uuid4(), D('160'), [x])
    assert r.provisional_regions is None
    assert any('coverage' in b for b in r.blockers)
