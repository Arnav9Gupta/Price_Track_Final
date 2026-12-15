#!/usr/bin/env python3
"""Rollback-only full approval submission + notification ODBC probe (PriceTrack_Dev).

PowerShell (from Price_Track_Final\\backend, venv active, .env loaded):

    $env:PYTHONPATH = (Resolve-Path .\\src).Path
    $env:APPROVAL_SUBMIT_ROLLBACK_PROBE_APPROVED = 'YES'
    python scripts/probe_approval_submit_rollback.py
"""
from __future__ import annotations

import os
import sys
import traceback

from sqlalchemy.orm import Session

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from price_track.config import get_settings  # noqa: E402
from price_track.db.connections import create_connections  # noqa: E402
from price_track.diagnostics.approval_submit_rollback_probe import (  # noqa: E402
    EXPECTED_CASE_ID,
    SubmitProbeAbort,
    assert_config_database,
    assert_connected_database,
    assert_probe_session_uses_connection,
    capture_case_probe_snapshot,
    capture_notification_event_ids,
    resolve_submit_probe_target,
    run_submit_probe_schema_preflight,
    rollback_outer_transaction,
    run_confirmed_submit_in_probe,
    verify_no_durable_submit_changes,
    verify_submit_probe_persistence,
)
from price_track.diagnostics.vfr_decimal_bind_probe import (  # noqa: E402
    ProbeAbort,
    TARGET_PROPOSAL_NUMBER,
)


def main() -> int:
    if os.getenv('APPROVAL_SUBMIT_ROLLBACK_PROBE_APPROVED') != 'YES':
        print('Set APPROVAL_SUBMIT_ROLLBACK_PROBE_APPROVED=YES', file=sys.stderr)
        return 2
    try:
        cfg = get_settings()
        assert_config_database(cfg)
    except (SubmitProbeAbort, ProbeAbort) as exc:
        print(str(exc), file=sys.stderr)
        return getattr(exc, 'exit_code', 2)
    except Exception as exc:
        print(f'config_error {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2

    db = create_connections(cfg)
    target = None
    baseline = None
    exit_code = 0
    conn = None
    trans = None
    rolled_back = False
    try:
        conn = db.price_engine.connect()
        trans = conn.begin()
        db_name = assert_connected_database(conn)
        print(f'database={db_name}')
        print(f'proposal_number={TARGET_PROPOSAL_NUMBER!r}')
        print(f'expected_case_id={EXPECTED_CASE_ID}')

        with Session(bind=conn, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
            assert_probe_session_uses_connection(session, conn)
            run_submit_probe_schema_preflight(session, abort_class=SubmitProbeAbort)
            print('schema_preflight_ok')
            target = resolve_submit_probe_target(session)
            print(f'opportunity_id={target.opportunity_id!r}')
            print(f'pre_submit_version_id={target.version_id}')
            baseline = capture_case_probe_snapshot(session, target.case_id)
            notification_before = capture_notification_event_ids(session, target.case_id)
            result, guard = run_confirmed_submit_in_probe(
                session,
                target=target,
                project_sessions_factory=db.project_sessions,
                connection=conn,
            )
            print('submit_ok', f"request_id={result.get('request_id')}", f"version_id={result.get('version_id')}")
            print(
                'price_transaction_guard',
                f'commit_attempts={guard.commit_attempts}',
                f'rollback_attempts={guard.rollback_attempts}',
            )
            summary = verify_submit_probe_persistence(
                session,
                case_id=target.case_id,
                submit_result=result,
                notification_event_ids_before=notification_before,
            )
            print(
                'persistence_ok',
                f"submitted_version_id={summary['submitted_version_id']}",
                f"new_events={len(summary['new_notification_event_ids'])}",
                f"new_recipients={summary['new_workflow_recipient_count']}",
            )
    except SubmitProbeAbort as exc:
        exit_code = exc.exit_code
        print(f'probe_aborted: {exc}', file=sys.stderr)
    except Exception as exc:
        exit_code = 1
        print(f'probe_failed: {type(exc).__name__}: {exc}', file=sys.stderr)
        traceback.print_exc()
    finally:
        rolled_back = rollback_outer_transaction(trans)
        if conn is not None:
            conn.close()
        if rolled_back:
            print('transaction_rolled_back')

    if target is None or baseline is None:
        return exit_code

    try:
        verify_no_durable_submit_changes(db.price_engine, baseline=baseline)
    except Exception as exc:
        print(f'post_rollback_verify_failed: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 4

    print('no durable changes')
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())