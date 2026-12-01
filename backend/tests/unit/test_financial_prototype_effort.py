"""Independent expected values from prototype calcRow (HPM=160, bill 0–100) vs Step 6E effort."""
from decimal import Decimal as D

import pytest

from price_track.calculations.approved_core import ApprovedResourceInput, calculate_resource
from price_track.calculations.workbook import EffortInputs


def prototype_billable_hours(people, months, hpm, bill_pct):
    """prototypeScript.reference.js calcRow: h = ppl * mo * HPM * bill/100"""
    return D(str(people)) * D(str(months)) * D(str(hpm)) * (D(str(bill_pct)) / D(100))


def test_prototype_billable_hours_match_effort():
    inputs = EffortInputs(
        people=D('2'),
        months=D('6'),
        hours_per_month=D('160'),
        billability_pct=D('0.8'),
    )
    from price_track.calculations.workbook import effort

    h_proto = prototype_billable_hours(2, 6, 160, 80)
    h_live = effort(inputs)['billable_hours']
    assert h_proto == h_live


def test_prototype_row_cost_when_unused_covered():
    """covered=True: cost on billable hours only (Live unused_capacity_covered=True)."""
    billable = prototype_billable_hours(1, 1, 160, 80)
    cost_rate = D('50')
    price_rate = D('100')
    expected_cost = billable * cost_rate
    expected_rev = billable * price_rate

    row = ApprovedResourceInput(
        'Onshore',
        EffortInputs(people=D('1'), months=D('1'), hours_per_month=D('160'), billability_pct=D('0.8')),
        cost_rate,
        price_rate,
        unused_capacity_covered=True,
    )
    result = calculate_resource(row)
    assert result.resource_cost == expected_cost
    assert result.revenue == expected_rev


def test_prototype_extra_unused_cost_equivalent_uncovered():
    """Prototype calc.ts extra when covered=No ~= committed hours * cost rate."""
    committed = prototype_billable_hours(1, 1, 160, 100)
    cost_rate = D('50')
    row = ApprovedResourceInput(
        'Onshore',
        EffortInputs(people=D('1'), months=D('1'), hours_per_month=D('160'), billability_pct=D('0.8')),
        cost_rate,
        D('100'),
        unused_capacity_covered=False,
    )
    result = calculate_resource(row)
    assert result.resource_cost == committed * cost_rate
    assert result.billable_hours == prototype_billable_hours(1, 1, 160, 80)


@pytest.mark.parametrize('bill_ui', [0, 50, 100])
def test_billability_fraction_conversion(bill_ui):
    inputs = EffortInputs(
        people=D('1'),
        months=D('1'),
        hours_per_month=D('160'),
        billability_pct=D(str(bill_ui)) / D(100),
    )
    from price_track.calculations.workbook import effort

    assert effort(inputs)['billable_hours'] == prototype_billable_hours(1, 1, 160, bill_ui)