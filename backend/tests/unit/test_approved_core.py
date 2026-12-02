from decimal import Decimal as D
import pytest
from price_track.calculations.workbook import EffortInputs
from price_track.calculations.approved_core import (
    ApprovedResourceInput, calculate_resource, calculate_project, display_usd,
)


def row(side='Onshore', covered=True, currency='USD'):
    return ApprovedResourceInput(side, EffortInputs(people=D('1'), months=D('1'),
        hours_per_month=D('160'), billability_pct=D('.8')),
        D('50'), D('100'), covered, currency)


def test_unused_capacity_covered_bears_full_commitment():
    r = calculate_resource(row(covered=True))
    assert (r.committed_hours, r.billable_hours, r.resource_cost, r.revenue) == (160, 128, 8000, 12800)


def test_unused_capacity_not_covered_billable_only():
    r = calculate_resource(row(covered=False))
    assert (r.resource_cost, r.revenue, r.cm_pct) == (6400, 12800, D('.5'))


def test_bench_and_saved_cost_overall_only():
    p = calculate_project([row('Onshore'), row('Offshore', False)], saved_additional_cost=D('1000'))
    assert p.resource_cost == D('14400')
    assert p.bench_cost == D('720')
    assert p.total_cost == D('16120')
    assert p.total_revenue == D('25600')
    assert p.regions['Onshore']['resource_cost'] == D('8000')
    assert p.regions['Offshore']['resource_cost'] == D('6400')
    assert p.gm_targets == {'Onshore': D('.35'), 'Offshore': D('.40')}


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
