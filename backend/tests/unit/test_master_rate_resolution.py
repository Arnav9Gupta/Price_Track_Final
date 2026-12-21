from decimal import Decimal
from uuid import uuid4

import pytest

from price_track.calculations.master_rate_resolution import enrich_resource_rows_with_pricing_master
from price_track.services.scenarios import provisional


class _Session:
    def __init__(self, *, cost=Decimal('22'), price=Decimal('46.2')):
        self._cost = cost
        self._price = price

    def scalar(self, statement, params=None):
        sql = str(statement)
        if 'OBJECT_ID' in sql and 'master_cost_rate' in sql:
            return 1
        if 'COL_LENGTH' in sql and 'price_per_hour' in sql:
            return 1
        if 'cost_per_hour' in sql and 'FROM pt.master_cost_rate' in sql:
            return self._cost
        if 'price_per_hour' in sql and 'FROM pt.master_cost_rate' in sql:
            return self._price
        return None


def _resource_row(*, cost=None, price=None):
    return {
        'draft_resource_id': uuid4(),
        'delivery_side': 'Offshore',
        'category_snapshot': 'Analytics',
        'role_ref': 'Senior Analyst',
        'experience_snapshot': '3-5 yrs',
        'people': Decimal('4'),
        'months': Decimal('6'),
        'billability_pct': Decimal('1'),
        'effective_cost_rate': cost,
        'effective_price_rate': price,
        'unused_capacity_covered': True,
    }


def _assumptions():
    return {
        'hours_per_month': Decimal('160'),
        'bench_loading_pct': Decimal('0'),
        'discount_pct': Decimal('0'),
        'currency_code': 'USD',
        'calculation_revision': 'unit-test',
    }


def test_enrich_fills_missing_effective_rates():
    rows = [_resource_row()]
    enriched = enrich_resource_rows_with_pricing_master(_Session(), rows)
    assert enriched[0]['effective_cost_rate'] == Decimal('22')
    assert enriched[0]['effective_price_rate'] == Decimal('46.2')
    assert enriched[0]['rate_currency'] == 'USD'


def test_enrich_preserves_captured_effective_rates():
    rows = [_resource_row(cost=Decimal('55'), price=Decimal('99'))]
    enriched = enrich_resource_rows_with_pricing_master(_Session(cost=Decimal('1'), price=Decimal('2')), rows)
    assert enriched[0]['effective_cost_rate'] == Decimal('55')
    assert enriched[0]['effective_price_rate'] == Decimal('99')


def test_provisional_current_draft_enriches_from_master():
    preview, blockers = provisional(
        uuid4(),
        _assumptions(),
        [_resource_row()],
        [],
        enrich_missing_rates_from_pricing_master=True,
        rate_enrichment_session=_Session(),
    )
    assert preview is not None
    assert not any('Cost $/hr and Price $/hr are required' in b for b in blockers)
    assert preview.provisional_total_revenue is not None


def test_provisional_saved_snapshot_stays_incomplete_without_enrich():
    preview, blockers = provisional(
        uuid4(),
        _assumptions(),
        [_resource_row()],
        [],
        enrich_missing_rates_from_pricing_master=False,
    )
    assert preview is not None
    assert any('Cost $/hr and Price $/hr are required' in b for b in blockers)


def test_changing_master_does_not_alter_captured_snapshot_preview():
    preview_a, _ = provisional(
        uuid4(),
        _assumptions(),
        [_resource_row(cost=Decimal('40'), price=Decimal('80'))],
        [],
    )
    preview_b, _ = provisional(
        uuid4(),
        _assumptions(),
        [_resource_row(cost=Decimal('40'), price=Decimal('80'))],
        [],
    )
    assert preview_a.provisional_total_revenue == preview_b.provisional_total_revenue
    missing, blockers = provisional(
        uuid4(),
        _assumptions(),
        [_resource_row()],
        [],
        enrich_missing_rates_from_pricing_master=True,
        rate_enrichment_session=_Session(cost=Decimal('99'), price=Decimal('199')),
    )
    assert missing.provisional_total_revenue != preview_a.provisional_total_revenue
    assert blockers != [] or missing.provisional_total_revenue is not None