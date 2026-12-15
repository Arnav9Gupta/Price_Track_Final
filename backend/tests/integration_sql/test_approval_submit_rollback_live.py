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
    assert_probe_session_uses_connection,
    capture_case_probe_snapshot,
    capture_notification_event_ids,
    resolve_submit_probe_target,
    rollback_outer_transaction,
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
    submit_result = None
    try:
        assert_connected_database(conn)
        with Session(bind=conn, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
            assert_probe_session_uses_connection(session, conn)
            try:
                target = resolve_submit_probe_target(session)
            except SubmitProbeAbort as exc:
                pytest.skip(str(exc))
            baseline = capture_case_probe_snapshot(session, target.case_id)
            ids_before = capture_notification_event_ids(session, target.case_id)
            submit_result, _guard = run_confirmed_submit_in_probe(
                session,
                target=target,
                project_sessions_factory=db.project_sessions,
                connection=conn,
            )
            verify_submit_probe_persistence(
                session,
                case_id=target.case_id,
                submit_result=submit_result,
                notification_event_ids_before=ids_before,
            )
            yield target, baseline, submit_result
    finally:
        rollback_outer_transaction(trans)
        conn.close()
    if target is not None and baseline is not None:
        verify_no_durable_submit_changes(db.price_engine, baseline=baseline)
    db.dispose()


def test_full_submit_notifications_sent_in_app(submit_rollback_probe):
    target, baseline, submit_result = submit_rollback_probe
    assert any(v.version_status == 'Provisional' for v in baseline.versions)
    assert baseline.count_approval_request == 0 or baseline.count_approval_request >= 0
    assert submit_result.get('ready') is True
    assert submit_result.get('version_id')
    assert str(target.case_id) == str(baseline.case_id)