from datetime import datetime
from decimal import Decimal as D
from uuid import uuid4
import pytest
from price_track.calculations.saved_additional_costs import aggregate_saved_costs
from price_track.services.financial import preview_inputs


def item(code, amount=None, *, partial=False):
    return {'cost_code': code, 'committed_total_cost': amount,
            'saved_by': uuid4() if amount is not None or partial else None,
            'saved_at': datetime(2026, 11, 25) if amount is not None else None}


def resource(side='Onshore'):
    return {'draft_resource_id': uuid4(), 'delivery_side': side,
            'people': D('1'), 'months': D('1'), 'billability_pct': D('.8'),
            'effective_cost_rate': D('50'), 'effective_price_rate': D('100'),
            'unused_capacity_covered': True, 'rate_currency': 'USD'}


def test_saved_only_and_category_filter():
    rows = [item('PT5B_1', D('100')), item('PT5B_2', D('200')),
            item('PT5B_3'), item('PT5B_4', D('300')),
            item('PT5B_5', D('999'))]
    assert aggregate_saved_costs(rows) == (D('600'), 3)


def test_empty_success_is_zero():
    assert aggregate_saved_costs([]) == (D('0'), 0)


def test_partial_save_fails_closed():
    with pytest.raises(ValueError, match='Incomplete'):
        aggregate_saved_costs([item('PT5B_1', partial=True)])


def test_negative_saved_cost_rejected():
    with pytest.raises(ValueError, match='Negative'):
        aggregate_saved_costs([item('PT5B_1', D('-1'))])


def test_provisional_overall_only_regional_unchanged():
    r = preview_inputs(uuid4(), D('160'), [resource(), resource('Offshore')],
                       saved_additional_cost=D('1000'), saved_cost_items=4)
    assert r.status == 'blocked' and r.total_cost is None
    assert r.provisional_regions['Onshore']['resource_cost'] == D('6400')
    assert r.provisional_regions['Offshore']['resource_cost'] == D('6400')
    assert r.provisional_bench_base_cost == D('640')
    assert r.provisional_chargeable_unused_cost == D('3200')
    assert r.provisional_bench_cost == D('3840')
    assert r.provisional_total_cost == D('17640')
    assert r.provisional_total_revenue == D('25600')
    assert r.provisional_overall_cm_pct == (D('25600') - D('17640')) / D('25600')
    assert r.saved_cost_items == 4
    assert r.projected_onshore_gm_pct == D('0.35')
    assert r.projected_offshore_gm_pct == D('0.40')


def test_without_explicit_saved_cost_defaults_to_zero():
    r = preview_inputs(uuid4(), D('160'), [resource()])
    assert r.provisional_total_cost is not None
    assert r.saved_additional_cost == D('0')


def test_bad_save_metadata_blocks_overall():
    r = preview_inputs(uuid4(), D('160'), [resource()], saved_cost_error=True)
    assert r.provisional_total_cost is None
    assert any('inconsistent committed' in b for b in r.blockers)

class FakeResult:
    def __init__(self, rows):
        self.rows = rows
    def mappings(self):
        return self
    def all(self):
        return self.rows

class FakeSession:
    def __init__(self, rows):
        self.rows = rows
    def execute(self, sql, params):
        statement = str(sql)
        assert 'pt.draft_additional_cost' in statement
        assert 'pt.additional_cost_type' in statement
        assert 'c.draft_id=:draft_id' in statement
        assert 'PT5B_1' in statement and 'PT5B_4' in statement
        assert 'staged_' not in statement
        assert params['draft_id'] == str(self.expected_draft)
        return FakeResult(self.rows)


def test_repository_reads_committed_fields_for_requested_draft():
    from price_track.repositories.additional_costs import AdditionalCostRepository
    draft = uuid4()
    session = FakeSession([item('PT5B_1', D('1000'))])
    session.expected_draft = draft
    assert len(AdditionalCostRepository(session).rows_for_draft(draft)) == 1
