"""FIN-03 bench assumption policy and snapshot blocker parity."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from price_track.calculations.approved_core import BENCH_RATE, CALCULATION_REVISION_LABEL
from price_track.calculations.financial_assumptions import (
    BENCH_ASSUMPTION_BLOCKER,
    INVALID_BENCH_RANGE_BLOCKER,
    bench_assumption_blockers,
    draft_assumption_blockers,
)
from price_track.schemas.cases import CreateCase
from price_track.services.financial_snapshot import financial_snapshot_readiness


@pytest.fixture
def fin03_mandatory_bench_policy(monkeypatch):
    monkeypatch.setenv('FIN03_MANDATORY_BENCH_POLICY', 'true')
    yield
    monkeypatch.delenv('FIN03_MANDATORY_BENCH_POLICY', raising=False)


def test_bench_rate_is_fin03_five_percent():
    assert BENCH_RATE == Decimal('0.05')


@pytest.mark.parametrize('fraction', [Decimal('0'), Decimal('0.05'), Decimal('0.10'), Decimal('0.15')])
def test_dynamic_bench_allowed_when_mandatory_policy_off(fraction):
    assert bench_assumption_blockers(fraction) == ()


def test_ten_percent_bench_produces_blocker_when_mandatory_policy_on(fin03_mandatory_bench_policy):
    blockers = bench_assumption_blockers(Decimal('0.10'))
    assert blockers == (BENCH_ASSUMPTION_BLOCKER,)


def test_five_percent_bench_has_no_assumption_blocker():
    assert bench_assumption_blockers(Decimal('0.05')) == ()
    assert bench_assumption_blockers('0.0500') == ()


def test_invalid_bench_range_blocked():
    assert bench_assumption_blockers(Decimal('1.1')) == (INVALID_BENCH_RANGE_BLOCKER,)


def test_draft_assumption_blockers_include_bench_and_currency(fin03_mandatory_bench_policy):
    blockers = draft_assumption_blockers(
        {
            'currency_code': 'EUR',
            'bench_loading_pct': Decimal('0.10'),
        },
    )
    assert any('FX' in b for b in blockers)
    assert BENCH_ASSUMPTION_BLOCKER in blockers


def test_financial_snapshot_surfaces_saved_blockers_instead_of_generic_only():
    payload = {
        'provisional_total_revenue': None,
        'provisional_total_cost': None,
        'blockers': [BENCH_ASSUMPTION_BLOCKER],
    }
    normalized, readiness = financial_snapshot_readiness(payload)
    assert normalized is None
    assert readiness == [BENCH_ASSUMPTION_BLOCKER]


def test_create_case_accepts_variable_bench_when_policy_off():
    row = CreateCase(
        opportunity_id='006TEST',
        currency_code='USD',
        hours_per_month=Decimal('160'),
        bench_loading_pct=Decimal('0.10'),
    )
    assert row.bench_loading_pct == Decimal('0.10')


def test_create_case_rejects_non_fin03_bench_when_mandatory(fin03_mandatory_bench_policy):
    with pytest.raises(ValidationError):
        CreateCase(
            opportunity_id='006TEST',
            currency_code='USD',
            hours_per_month=Decimal('160'),
            bench_loading_pct=Decimal('0.10'),
        )


def test_create_case_accepts_fin03_bench():
    row = CreateCase(
        opportunity_id='006TEST',
        currency_code='USD',
        hours_per_month=Decimal('160'),
        bench_loading_pct=Decimal('0.05'),
    )
    assert row.bench_loading_pct == BENCH_RATE


def test_calculation_revision_label_documents_engine():
    assert 'FIN03' in CALCULATION_REVISION_LABEL


def test_effective_bench_rate_uses_stored_ten_percent_when_mandatory_policy_off():
    from price_track.calculations.financial_assumptions import effective_bench_rate

    assert effective_bench_rate(Decimal('0.10')) == Decimal('0.10')


def test_provisional_snapshot_with_ten_percent_recalculates_totals_when_policy_off():
    from uuid import uuid4

    from price_track.services.scenarios import provisional

    case = str(uuid4())
    catalog = [
        dict(
            cost_type_id=str(uuid4()),
            cost_code='PT5B_1',
            cost_item_name='x',
            fixed_notes='y',
        ),
    ]
    assumptions = {
        'hours_per_month': Decimal('160'),
        'bench_loading_pct': Decimal('0.10'),
        'discount_pct': None,
        'currency_code': 'USD',
        'calculation_revision': 'PROVISIONAL-UNVERIFIED-CALCULATOR',
    }
    resources = [
        dict(
            draft_resource_id=str(uuid4()),
            delivery_side='Onshore',
            people=Decimal('2'),
            months=Decimal('6'),
            billability_pct=Decimal('0.8'),
            unused_capacity_covered=False,
            effective_cost_rate=Decimal('50'),
            effective_price_rate=Decimal('100'),
            rate_currency='USD',
        ),
    ]
    costs = [
        dict(
            cost_type_id=catalog[0]['cost_type_id'],
            quantity=Decimal('2'),
            unit_cost=Decimal('10'),
            months=Decimal('1'),
        ),
    ]
    preview, blockers = provisional(case, assumptions, resources, costs)
    assert preview is not None
    assert preview.provisional_total_revenue is not None
    assert BENCH_ASSUMPTION_BLOCKER not in blockers
    assert preview.provisional_bench_base_cost == Decimal('7680')