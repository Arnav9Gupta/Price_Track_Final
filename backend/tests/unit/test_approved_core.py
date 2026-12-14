from decimal import Decimal as D
import pytest
from price_track.calculations.workbook import EffortInputs
from price_track.calculations.approved_core import (
    ANNUAL_HOURS,
    ApprovedResourceInput,
    calculate_resource,
    calculate_project,
    display_usd,
)


def row(side='Onshore', covered=True, currency='USD', bill=D('.8')):
    return ApprovedResourceInput(
        side,
        EffortInputs(people=D('1'), months=D('1'), hours_per_month=D('160'), billability_pct=bill),
        D('50'),
        D('100'),
        covered,
        currency,
    )


def test_resource_cost_uses_billable_hours_only():
    r = calculate_resource(row(covered=True))
    assert (r.committed_hours, r.billable_hours, r.resource_cost, r.revenue) == (160, 128, 6400, 12800)
    assert r.chargeable_unused_cost == D('1600')


def test_chargeable_zero_when_not_covered():
    r = calculate_resource(row(covered=False))
    assert (r.resource_cost, r.revenue, r.chargeable_unused_cost) == (6400, 12800, D(0))


def test_chargeable_zero_at_full_billability():
    r = calculate_resource(row(covered=True, bill=D('1')))
    assert r.chargeable_unused_cost == D(0)
    assert r.resource_cost == D('8000')


def test_bench_includes_chargeable_unused():
    p = calculate_project([row('Onshore'), row('Offshore', covered=False)], saved_additional_cost=D('1000'))
    assert p.resource_cost == D('12800')
    assert p.bench_base_cost == D('640')
    assert p.chargeable_unused_cost == D('1600')
    assert p.bench_cost == D('2240')
    assert p.total_cost == D('16040')
    assert p.total_revenue == D('25600')
    assert p.regions['Onshore']['resource_cost'] == D('6400')
    assert p.regions['Offshore']['resource_cost'] == D('6400')


def test_bench_scales_with_draft_loading_pct():
    rows = [row('Onshore'), row('Offshore', covered=False)]
    p5 = calculate_project(rows, saved_additional_cost=D('0'), bench_loading_pct=D('0.05'))
    p10 = calculate_project(rows, saved_additional_cost=D('0'), bench_loading_pct=D('0.10'))
    assert p10.bench_base_cost == p5.bench_base_cost * 2


def test_annual_hours_constant():
    assert ANNUAL_HOURS == D('1920')


def test_zero_revenue_is_undefined_cm():
    r = row()
    r = ApprovedResourceInput(r.side, r.effort_inputs, r.effective_cost_rate, D('0'), True)
    assert calculate_project([r], saved_additional_cost=D('0')).overall_cm_pct is None


@pytest.mark.parametrize('bad', [D('-1'), D('NaN')])
def test_reject_invalid_additional_cost(bad):
    with pytest.raises(ValueError):
        calculate_project([row()], saved_additional_cost=bad)


def test_non_usd_fails_closed():
    with pytest.raises(ValueError, match='FX'):
        calculate_resource(row(currency='INR'))


def test_explicit_rounding():
    assert display_usd(D('1.235'), rounding='ROUND_HALF_UP') == D('1.24')
    with pytest.raises(ValueError):
        display_usd(D('1.235'), rounding='unspecified')


def test_acceptance_test_four_and_five():
    """People=1, Months=2, 80% bill, cost=30, price=50."""
    inp = ApprovedResourceInput(
        'Onshore',
        EffortInputs(people=D('1'), months=D('2'), hours_per_month=D('160'), billability_pct=D('0.8')),
        D('30'),
        D('50'),
        True,
    )
    r = calculate_resource(inp)
    assert r.billable_hours == D('256')
    assert r.resource_cost == D('7680')
    assert r.revenue == D('12800')
    assert r.chargeable_unused_cost == D('1920')
    p = calculate_project([inp], saved_additional_cost=D('500'))
    assert p.bench_base_cost == D('384')
    assert p.bench_cost == D('2304')
    assert p.total_cost == D('10484')
    assert p.overall_cm_pct == (D('12800') - D('10484')) / D('12800')

    inp_no = ApprovedResourceInput(
        'Onshore',
        EffortInputs(people=D('1'), months=D('2'), hours_per_month=D('160'), billability_pct=D('0.8')),
        D('30'),
        D('50'),
        False,
    )
    p2 = calculate_project([inp_no], saved_additional_cost=D('500'))
    assert p2.bench_cost == D('384')
    assert p2.total_cost == D('8564')