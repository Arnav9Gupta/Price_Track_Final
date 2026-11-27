import json
from pathlib import Path
from uuid import uuid4
from decimal import Decimal as D
import pytest
from price_track.calculations.workbook import *
from price_track.services.financial import preview_inputs

@pytest.mark.parametrize('index',[0,1])
def test_cached_workbook_parity(index):
    fixture=json.loads((Path(__file__).parents[1]/'fixtures/workbook_rows.json').read_text())[index]['cells']
    v={k:D(value) for k,value in fixture.items()}
    inputs=EffortInputs(people=v['F9'],months=v['G9'],billability_pct=v['H9'],hours_per_month=v['O4'])
    cost=workbook_row_cost(effort(inputs)['billable_hours'],v['I9'])
    revenue=workbook_target_revenue(cost,v['E5'])
    # Cached Excel doubles are compared numerically, not as an invented cents-rounding rule.
    assert abs(cost-v['L9'])<D('0.000000001')
    assert abs(revenue-v['M9'])<D('0.000000001')

@pytest.mark.parametrize('fraction,hours',[(D(0),D(0)),(D(1),D(160)),(D('.8'),D(128))])
def test_billability(fraction,hours):
    assert effort(EffortInputs(people=1,months=1,hours_per_month=160,billability_pct=fraction))['billable_hours']==hours

def test_missing_totals_not_zero():
    r=preview_inputs(uuid4(),D(160),[])
    assert r.status=='blocked' and r.total_cost is None and 'No resource estimates' in r.blockers

def test_margin_boundaries():
    assert contribution_margin(D(50),D(100))==D('.5')
    assert contribution_margin(D(50),D(0)) is None
    with pytest.raises(ValueError):workbook_target_revenue(D(50),D(1))
    with pytest.raises(ValueError):workbook_row_cost(D(10),D(-1))
    with pytest.raises(ValueError):workbook_row_cost(10.0,D(1))
