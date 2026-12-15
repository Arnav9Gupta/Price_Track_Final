"""Rollback-only full approval submit + notification persistence (PriceTrack_Dev)."""
import os

import pytest
from sqlalchemy.orm import Session

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.diagnostics.approval_submit_rollback_probe import (
    SubmitProbeAbort,
    assert_config_database,
    assert_connected_database,
    capture_submit_probe_baseline,
    resolve_submit_probe_target,
    run_confirmed_submit_in_probe,
    verify_no_durable_submit_changes,
    verify_submit_probe_persistence,
)
from price_track.diagnostics.vfr_decimal_bind_probe import ProbeAbort

pytestmark = pytest.mark.integration_sql

OPT_IN = {
    'RUN_APPROVAL_SUBMIT_ROLLBACK_TEST': '1',
    'APPROVAL_SUBMIT_ROLLBACK_PROBE_APPROVED': 'YES',
}


@pytest.fixture
def submit_rollback_probe():
    for name, value in OPT_IN.items():
        if os.getenv(name) != value:
            pytest.skip(f'{name}={value!r} required')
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
        with Session(bind=conn, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
            try:
                target = resolve_submit_probe_target(session)
            except SubmitProbeAbort as exc:
                pytest.skip(str(exc))
            baseline = capture_submit_probe_baseline(session, target)
            run_confirmed_submit_in_probe(
                session,
                target=target,
                project_sessions_factory=db.project_sessions,
            )
            verify_submit_probe_persistence(session, target=target)
            yield target, baseline
    finally:
        if trans.is_active:
            trans.rollback()
        conn.close()
    if target is not None and baseline is not None:
        verify_no_durable_submit_changes(db.price_engine, baseline=baseline)
    db.dispose()


def test_full_submit_notifications_sent_in_app(submit_rollback_probe):
    target, baseline = submit_rollback_probe
    assert baseline.version_status == 'Provisional'
    assert baseline.pending_approval_count == 0
    assert target.case_id is not None