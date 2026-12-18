"""Legacy scenario contract and provisional bench parity."""
from decimal import Decimal
from uuid import uuid4

import pytest

from price_track.calculations.financial_assumptions import BENCH_ASSUMPTION_BLOCKER
from price_track.services.scenario_snapshot_completeness import (
    classify_legacy_scenario,
    scenario_snapshot_is_complete,
)
from price_track.services.scenarios import provisional

def _legacy_header():
    return {
        'snapshot_contract_version': None,
        'captured_draft_revision': None,
        'input_fingerprint': 'abc',
    }


def test_null_contract_version_is_incomplete():
    header = _legacy_header()
    assumptions = {
        'hours_per_month': Decimal('160'),
        'bench_loading_pct': Decimal('0.10'),
        'discount_pct': None,
        'currency_code': 'USD',
        'calculation_revision': 'PROVISIONAL-UNVERIFIED-CALCULATOR',
    }
    assert scenario_snapshot_is_complete(header, [], [], assumptions) is False
    assert classify_legacy_scenario(header, [], [], assumptions) in {'B', 'C'}


def test_provisional_ten_percent_calculates_under_mandatory_fin03(monkeypatch):
    monkeypatch.setenv('FIN03_MANDATORY_BENCH_POLICY', 'true')
    case = str(uuid4())
    assumptions = {
        'hours_per_month': Decimal('160'),
        'bench_loading_pct': Decimal('0.10'),
        'discount_pct': None,
        'currency_code': 'USD',
        'calculation_revision': 'PROVISIONAL-UNVERIFIED-CALCULATOR',
    }
    resources = [
        dict(
            scenario_resource_id=str(uuid4()),
            draft_resource_id=str(uuid4()),
            delivery_side='Onshore',
            people=Decimal('2'),
            months=Decimal('6'),
            billability_pct=Decimal('0.8'),
            unused_capacity_covered=False,
            effective_cost_rate=Decimal('55'),
            effective_price_rate=Decimal('105'),
            rate_currency='USD',
            category_snapshot='x',
            role_ref='y',
            experience_snapshot='z',
            location_type='Onshore',
            notes='',
            rate_source_ref='seed',
            original_cost_rate=Decimal('55'),
            original_price_rate=Decimal('105'),
        ),
    ]
    preview, blockers = provisional(case, assumptions, resources, [])
    assert preview is not None
    assert preview.provisional_total_revenue is not None
    assert BENCH_ASSUMPTION_BLOCKER not in blockers