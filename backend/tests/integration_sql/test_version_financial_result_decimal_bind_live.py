"""Rollback-only ODBC bind probe for pt.version_financial_result (PriceTrack_Dev)."""
import os

import pytest
from decimal import Decimal
from sqlalchemy.orm import Session

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.diagnostics.vfr_decimal_bind_probe import (
    ProbeAbort,
    EXPECTED_PERSISTED,
    TARGET_PROPOSAL_NUMBER,
    assert_config_database,
    assert_connected_database,
    resolve_probe_target,
    run_submission_order_financial_insert,
    verify_no_durable_changes,
)

pytestmark = pytest.mark.integration_sql

OPT_IN = {
    'RUN_VFR_DECIMAL_BIND_TEST': '1',
    'VFR_DECIMAL_BIND_ROLLBACK_APPROVED': 'YES',
}


@pytest.fixture
def rollback_probe():
    for name, value in OPT_IN.items():
        if os.getenv(name) != value:
            pytest.skip(f'{name}={value!r} required for live ODBC probe')
    cfg = get_settings()
    if cfg.app_env != 'development':
        pytest.skip('development app_env required')
    try:
        assert_config_database(cfg)
    except ProbeAbort as exc:
        pytest.skip(str(exc))
    db = create_connections(cfg)
    conn = db.price_engine.connect()
    trans = conn.begin()
    target = None
    baseline = None
    try:
        assert_connected_database(conn)
        with Session(bind=conn, join_transaction_mode='create_savepoint') as session:
            try:
                target, baseline = resolve_probe_target(session)
            except ProbeAbort as exc:
                pytest.skip(str(exc))
            yield session, target, baseline, db
    finally:
        if trans.is_active:
            trans.rollback()
        conn.close()
    if target is not None and baseline is not None:
        verify_no_durable_changes(db.price_engine, target=target, baseline=baseline)


def test_version_financial_result_insert_live_decimals_no_hy104(rollback_probe):
    session, target, baseline, _db = rollback_probe
    assert target.proposal_number == TARGET_PROPOSAL_NUMBER
    assert baseline.version_status == 'Provisional'
    assert baseline.financial_result_count == 0
    assert baseline.pending_approval_count == 0

    row = run_submission_order_financial_insert(session, target=target)
    assert row['total_projected_gm_pct'] == EXPECTED_PERSISTED['total_projected_gm_pct']
    assert row['cm_pct'] == EXPECTED_PERSISTED['cm_pct']
    assert row['total_cost'] == EXPECTED_PERSISTED['total_cost']
    assert row['total_revenue'] == EXPECTED_PERSISTED['total_revenue']
    assert row['total_projected_gm_pct'] == Decimal('0.318162')
    assert row['cm_pct'] == Decimal('0.389722')
    # Fixture rolls back outer transaction and verify_no_durable_changes runs after close.