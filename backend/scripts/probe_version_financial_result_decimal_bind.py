#!/usr/bin/env python3
"""Manual rollback-only HY104 probe against PriceTrack_Dev (pyodbc + repository path).

PowerShell (from Price_Track_Final\\backend, venv active, .env loaded):

    $env:PYTHONPATH = (Resolve-Path .\\src).Path
    $env:VFR_DECIMAL_BIND_ROLLBACK_APPROVED = 'YES'
    python scripts/probe_version_financial_result_decimal_bind.py

Requires ALLOW_REMOTE_SQL_SERVER=yes when SQL_SERVER_HOST is not local (see .env).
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
from price_track.diagnostics.vfr_decimal_bind_probe import (  # noqa: E402
    ProbeAbort,
    TARGET_PROPOSAL_NUMBER,
    assert_config_database,
    assert_connected_database,
    resolve_probe_target,
    run_submission_order_financial_insert,
    verify_no_durable_changes,
)
from price_track.repositories.approval_persistence_schema import ApprovalPersistenceSchema  # noqa: E402


def main() -> int:
    if os.getenv('VFR_DECIMAL_BIND_ROLLBACK_APPROVED') != 'YES':
        print('Set VFR_DECIMAL_BIND_ROLLBACK_APPROVED=YES to run rollback-only probe.', file=sys.stderr)
        return 2

    try:
        cfg = get_settings()
        assert_config_database(cfg)
    except ProbeAbort as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f'config_error {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2

    db = create_connections(cfg)
    target = None
    baseline = None
    exit_code = 0
    probe_error: str | None = None

    with db.price_engine.connect() as conn:
        trans = conn.begin()
        try:
            db_name = assert_connected_database(conn)
            print(f'database={db_name}')
            print(f'proposal_number={TARGET_PROPOSAL_NUMBER!r}')

            with Session(bind=conn, join_transaction_mode='create_savepoint') as session:
                target, baseline = resolve_probe_target(session)
                print(f'opportunity_id={target.opportunity_id!r}')
                print(f'probe_version_id={target.version_id}')
                print(f'probe_case_id={target.case_id}')

                schema = ApprovalPersistenceSchema(session)
                gm_spec = schema.decimal_spec('version_financial_result', 'total_projected_gm_pct')
                if gm_spec is None:
                    raise ProbeAbort('total_projected_gm_pct decimal spec unavailable', exit_code=3)
                print(f'total_projected_gm_pct NUMERIC({gm_spec.precision},{gm_spec.scale})')

                row = run_submission_order_financial_insert(session, target=target)
                print(
                    'insert_ok',
                    f"gm={row['total_projected_gm_pct']}",
                    f"cm={row['cm_pct']}",
                    f"total_cost={row['total_cost']}",
                    f"total_revenue={row['total_revenue']}",
                )
        except ProbeAbort as exc:
            exit_code = exc.exit_code
            probe_error = str(exc)
            print(f'probe_aborted: {exc}', file=sys.stderr)
        except Exception as exc:
            exit_code = 1
            probe_error = f'{type(exc).__name__}: {exc}'
            print(f'probe_failed: {probe_error}', file=sys.stderr)
            traceback.print_exc()
        finally:
            if trans.is_active:
                trans.rollback()
            print('transaction_rolled_back')

    if target is None or baseline is None:
        if probe_error:
            print('post_rollback_verify_skipped (no probe target)', file=sys.stderr)
        return exit_code

    try:
        verify_no_durable_changes(db.price_engine, target=target, baseline=baseline)
    except Exception as exc:
        print(f'post_rollback_verify_failed: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 4

    print('no durable changes')
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())