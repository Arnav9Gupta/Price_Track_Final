"""D3B policy-neutral reference math. No database or live quote writes."""
from decimal import Decimal as D
import pytest
from pydantic import ValidationError

from price_track.calculations.workbook import EffortInputs, effort
from price_track.calculations.reference_totals import (
    WorkbookReferenceRow, reference_project, reference_price_revenue,
    compare_reference_revenue,
)


def row(side='Onshore', billability='0.8', people='2', cm='0.5'):
    return WorkbookReferenceRow(
        side, EffortInputs(people=D(people), months=D('6'),
                           hours_per_month=D('160'), billability_pct=D(billability)),
        D('55'), D(cm),
    )


def test_project_aggregation_excludes_unapproved_costs():
    result = reference_project([row(), row('Offshore', people='3')])
    assert result.cost == D('211200')
    assert result.target_revenue == D('422400')
    assert result.cm_pct == D('0.5')
    assert result.regions['Onshore'].cost == D('84480')
    assert result.regions['Offshore'].cost == D('126720')


def test_empty_project_has_undefined_cm():
    result = reference_project([])
    assert result.cost == result.target_revenue == 0
    assert result.cm_pct is None


@pytest.mark.parametrize('billability,expected', [('0','0'), ('1','1920'), ('0.8','1536')])
def test_billability_boundaries(billability, expected):
    result = effort(row(billability=billability).inputs)
    assert result['billable_hours'] == D(expected)


def test_price_based_comparison_does_not_override_workbook():
    values = compare_reference_revenue(D('1536'), D('55'), D('105'), D('0.5'))
    assert values == {
        'workbook_target_revenue': D('168960'),
        'price_based_revenue': D('161280'),
    }


@pytest.mark.parametrize('hours,rate', [(D('-1'),D('55')), (D('1'),D('-1')),
                                         (1.0,D('55')), (D('NaN'),D('55'))])
def test_invalid_price_comparator_inputs(hours, rate):
    with pytest.raises(ValueError):
        reference_price_revenue(hours, rate)


def test_fractional_hours_not_rounded_implicitly():
    assert reference_price_revenue(D('1.3333'), D('10.123456')) == D('13.4976038848')


def test_nonfinite_effort_input_rejected():
    with pytest.raises(ValidationError):
        EffortInputs(people=D('Infinity'), months=D('6'),
                     hours_per_month=D('160'), billability_pct=D('0.8'))
