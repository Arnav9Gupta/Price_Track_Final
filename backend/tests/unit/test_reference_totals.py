"""Workbook-only reference math; never authorizes live financial quotes."""
from decimal import Decimal as D
import json
from pathlib import Path
import pytest
from price_track.calculations.workbook import EffortInputs
from price_track.calculations.reference_totals import (
    WorkbookReferenceRow, reference_row, reference_regions,
)

FIXTURES = json.loads((Path(__file__).parents[1] / 'fixtures' / 'workbook_rows.json').read_text())


def make_row(side='Onshore', people='2', billability='0.8', cost='55', cm='0.5'):
    return WorkbookReferenceRow(side, EffortInputs(people=D(people), months=D('6'),
        hours_per_month=D('160'), billability_pct=D(billability)), D(cost), D(cm))


@pytest.mark.parametrize('index', [0, 1])
def test_reference_row_matches_cached_excel(index):
    cells = {k: D(v) for k, v in FIXTURES[index]['cells'].items()}
    side = 'Onshore' if 'Onshore' in FIXTURES[index].get('sheet', '') else 'Offshore'
    row = WorkbookReferenceRow(side, EffortInputs(people=cells['F9'],
        months=cells['G9'], hours_per_month=cells['O4'], billability_pct=cells['H9']),
        cells['I9'], cells['E5'])
    result = reference_row(row)
    assert abs(result.cost - cells['L9']) < D('0.000000001')
    assert abs(result.target_revenue - cells['M9']) < D('0.000000001')


def test_region_totals_and_cm_are_separate():
    totals = reference_regions([make_row(), make_row('Offshore', '3', cost='65')])
    assert totals['Onshore'].cost == D('84480')
    assert totals['Offshore'].cost == D('149760')
    assert totals['Onshore'].target_revenue == D('168960')
    assert totals['Offshore'].target_revenue == D('299520')
    assert totals['Onshore'].cm_pct == totals['Offshore'].cm_pct == D('0.5')


def test_empty_region_is_undefined_margin_not_zero():
    result = reference_regions([])
    assert result['Onshore'].cost == 0
    assert result['Onshore'].cm_pct is None


def test_zero_billability_has_undefined_margin():
    result = reference_regions([make_row(billability='0')])
    assert result['Onshore'].target_revenue == 0
    assert result['Onshore'].cm_pct is None


@pytest.mark.parametrize('cm', ['1', '-0.01'])
def test_invalid_target_cm_rejected(cm):
    with pytest.raises(ValueError):
        reference_row(make_row(cm=cm))


def test_invalid_side_rejected():
    with pytest.raises(ValueError):
        reference_row(make_row(side='Remote'))


def test_float_rate_rejected():
    with pytest.raises(ValueError):
        reference_row(WorkbookReferenceRow('Onshore', make_row().inputs, 55.0, D('0.5')))
