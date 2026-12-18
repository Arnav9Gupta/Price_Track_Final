"""pt.scenario_result DECIMAL persistence (HY104 bind compatibility)."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def _admin_settings(monkeypatch):
    monkeypatch.setattr(
        'price_track.services.administration.get_settings',
        lambda: SimpleNamespace(
            project_track_database='sandbox_project-track',
            price_track_database='PriceTrack_Dev',
        ),
    )
from price_track.repositories.scenario_result_decimal import (
    CALCULATED_TOTAL_COLUMNS,
    LIVE_STAGING_NORMALIZATION_EXAMPLES,
    SCENARIO_RESULT_DECIMAL_SPECS,
    prepare_assumption_binds,
    prepare_calculated_totals_binds,
    prepare_snapshot_binds,
    typed_scenario_result_update,
)
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.administration import AdministrationService


def test_live_staging_traceback_values_normalize_to_destination_scale():
    raw_cost, exp_cost = LIVE_STAGING_NORMALIZATION_EXAMPLES['total_cost']
    raw_rev, exp_rev = LIVE_STAGING_NORMALIZATION_EXAMPLES['total_revenue']
    raw_cm, exp_cm = LIVE_STAGING_NORMALIZATION_EXAMPLES['cm_pct']
    raw_gm, exp_gm = LIVE_STAGING_NORMALIZATION_EXAMPLES['projected_gm_pct']
    binds = prepare_calculated_totals_binds(
        total_cost=raw_cost,
        total_revenue=raw_rev,
        cm_pct=raw_cm,
        projected_gm_pct=raw_gm,
        scenario_id=uuid4(),
    )
    assert binds['total_cost'] == exp_cost
    assert binds['total_revenue'] == exp_rev
    assert binds['cm_pct'] == exp_cm
    assert binds['projected_gm_pct'] == exp_gm


def test_calculated_totals_negative_zero_and_null_projected_gm():
    binds = prepare_calculated_totals_binds(
        total_cost=Decimal('-258884.0000000'),
        total_revenue=Decimal('0'),
        cm_pct=Decimal('-0.408616593567251461988304093567251461988304093567251461988304'),
        projected_gm_pct=None,
        scenario_id=uuid4(),
    )
    assert binds['total_cost'] == Decimal('-258884.0000')
    assert binds['total_revenue'] == Decimal('0.0000')
    assert binds['cm_pct'] == Decimal('-0.408617')
    assert binds['projected_gm_pct'] is None


def test_assumption_insert_binds_respect_scales():
    normed = prepare_assumption_binds(
        {
            'hours_per_month': Decimal('160.999'),
            'bench_loading_pct': Decimal('0.050001'),
            'discount_pct': Decimal('0.123456'),
        },
    )
    assert normed['hours_per_month'] == Decimal('161.00')
    assert normed['bench_loading_pct'] == Decimal('0.0500')
    assert normed['discount_pct'] == Decimal('0.1235')


def test_snapshot_ratio_columns_decimal_19_6():
    snap = prepare_snapshot_binds(
        {
            'cola_fraction_snapshot': Decimal('1.234567890123456789'),
            'onshore_gm_ratio_snapshot': Decimal('0.320417519078947368421052631578947368421052631578947368421053'),
            'offshore_gm_ratio_snapshot': None,
            'overall_gm_ratio_snapshot': Decimal('0'),
        },
    )
    assert snap['cola_fraction_snapshot'] == Decimal('1.234568')
    assert snap['onshore_gm_ratio_snapshot'] == Decimal('0.320418')
    assert snap['offshore_gm_ratio_snapshot'] is None
    assert snap['overall_gm_ratio_snapshot'] == Decimal('0.000000')


def test_overflow_rejected_before_sql_bind():
    huge = Decimal('9' * 20 + '.0000')
    with pytest.raises(ValueError, match='does not fit NUMERIC'):
        prepare_calculated_totals_binds(
            total_cost=huge,
            total_revenue=Decimal('1'),
            cm_pct=Decimal('0.1'),
            projected_gm_pct=Decimal('0.1'),
            scenario_id=uuid4(),
        )


def test_invalid_decimal_rejected():
    with pytest.raises(ValueError, match='invalid decimal'):
        prepare_calculated_totals_binds(
            total_cost='not-a-number',
            total_revenue=Decimal('1'),
            cm_pct=Decimal('0.1'),
            projected_gm_pct=Decimal('0.1'),
            scenario_id=uuid4(),
        )


def test_typed_update_binds_explicit_numeric_precision():
    from price_track.repositories.sql_decimal_persistence import sqlalchemy_numeric_type

    for col in CALCULATED_TOTAL_COLUMNS:
        spec = SCENARIO_RESULT_DECIMAL_SPECS[col]
        numeric_type = sqlalchemy_numeric_type(spec)
        assert numeric_type.precision == spec.precision
        assert numeric_type.scale == spec.scale
        assert numeric_type.asdecimal is True
    stmt = typed_scenario_result_update(CALCULATED_TOTAL_COLUMNS, trailing_sql='calculated_at=SYSUTCDATETIME()')
    assert 'UPDATE pt.scenario_result' in str(stmt)
    assert 'calculated_at=SYSUTCDATETIME()' in str(stmt)


def test_write_scenario_calculated_totals_executes_typed_update():
    session = MagicMock()
    repo = ScenarioRepository(session)
    sid = uuid4()
    repo.write_scenario_calculated_totals(
        sid,
        total_cost=Decimal('258884.0000000'),
        total_revenue=Decimal('437760.000'),
        cm_pct=Decimal('0.408616593567251461988304093567251461988304093567251461988304'),
        projected_gm_pct=Decimal('0.320417519078947368421052631578947368421052631578947368421053'),
    )
    session.execute.assert_called_once()
    stmt, payload = session.execute.call_args[0]
    assert payload['total_cost'] == Decimal('258884.0000')
    assert payload['cm_pct'] == Decimal('0.408617')
    assert 'total_cost' in str(stmt)


def test_tech_coe_pricing_master_read_allowed_without_admin_grant():
    principal = SimpleNamespace(user_id=uuid4(), email='aarav.rao@example.com')
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
        repo=SimpleNamespace(
            active_admin_role=lambda *_: False,
            user_roles=lambda *_: ['tech_coe'],
        ),
    )
    service.authorize_pricing_master_read()


def test_pricing_master_read_denied_without_case_or_role_grant():
    principal = SimpleNamespace(user_id=uuid4(), email='other@example.com')
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
        repo=SimpleNamespace(active_admin_role=lambda *_: False, user_roles=lambda *_: []),
    )
    with pytest.raises(HTTPException) as err:
        service.authorize_pricing_master_read()
    assert err.value.status_code == 403


def test_write_scenario_calculated_totals_rejects_overflow_before_execute():
    session = MagicMock()
    repo = ScenarioRepository(session)
    with pytest.raises(ValueError, match='does not fit NUMERIC'):
        repo.write_scenario_calculated_totals(
            uuid4(),
            total_cost=Decimal('9' * 20),
            total_revenue=Decimal('1'),
            cm_pct=Decimal('0.1'),
            projected_gm_pct=Decimal('0.1'),
        )
    session.execute.assert_not_called()