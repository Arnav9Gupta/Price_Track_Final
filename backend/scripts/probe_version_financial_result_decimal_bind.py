#!/usr/bin/env python3
"""Manual rollback-only HY104 probe against PriceTrack_Dev (pyodbc + repository path).

PowerShell (from Price_Track_Final\\backend, venv active, .env loaded):

    $env:PYTHONPATH = (Resolve-Path .\\src).Path
    $env:VFR_DECIMAL_BIND_ROLLBACK_APPROVED = 'YES'
    python scripts/probe_version_financial_result_decimal_bind.py
"""
from __future__ import annotations

import os
import sys
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

# Ensure backend src on path when run as script.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from price_track.config import get_settings  # noqa: E402
from price_track.db.connections import create_connections  # noqa: E402
from price_track.repositories.approval_persistence_schema import ApprovalPersistenceSchema  # noqa: E402
from price_track.repositories.approval_writes import ApprovalWriteRepository  # noqa: E402

LIVE_AMOUNTS = {
    'onshore_cost': Decimal('803360.0000000000000000'),
    'offshore_cost': Decimal('228096.0000000000000000'),
    'bench_cost': Decimal('103145.60000000000000000000'),
    'additional_cost': Decimal('3.000000000000'),
    'total_cost': Decimal('1134604.60000000000000000000'),
    'total_revenue': Decimal('1859160.0000000000000000'),
    'projected_onshore_gm_pct': Decimal('0.35'),
    'projected_offshore_gm_pct': Decimal('0.40'),
    'total_projected_gm_pct': Decimal(
        '0.318162348113233933604423503087415822199272789862088254910820',
    ),
    'cm_pct': Decimal(
        '0.389721917425073689192968867660663955764969125841778007272101',
    ),
}


def main() -> int:
    if os.getenv('VFR_DECIMAL_BIND_ROLLBACK_APPROVED') != 'YES':
        print('Set VFR_DECIMAL_BIND_ROLLBACK_APPROVED=YES to run rollback-only probe.', file=sys.stderr)
        return 2
    cfg = get_settings()
    if cfg.price_track_database != 'PriceTrack_Dev':
        print('PriceTrack_Dev only.', file=sys.stderr)
        return 2
    db = create_connections(cfg)
    with db.price_engine.connect() as conn:
        db_name = conn.scalar(text('SELECT DB_NAME()'))
        print(f'database={db_name}')
        outer = conn.begin()
        try:
            with Session(bind=conn, join_transaction_mode='create_savepoint') as session:
                schema = ApprovalPersistenceSchema(session)
                gm_spec = schema.decimal_spec('version_financial_result', 'total_projected_gm_pct')
                print(f'total_projected_gm_pct NUMERIC({gm_spec.precision},{gm_spec.scale})')
                version_id = session.scalar(
                    text(
                        '''SELECT TOP (1) pv.version_id
                           FROM pt.pricing_version AS pv
                           WHERE pv.version_status = N'Provisional'
                             AND NOT EXISTS (
                                 SELECT 1 FROM pt.version_financial_result AS fr
                                 WHERE fr.version_id = pv.version_id
                             )
                           ORDER BY pv.captured_at DESC''',
                    ),
                )
                if version_id is None:
                    print('No provisional version without financial result.', file=sys.stderr)
                    return 3
                print(f'probe_version_id={version_id}')
                repo = ApprovalWriteRepository(session)
                repo.insert_version_financial_result(version_id=version_id, amounts=dict(LIVE_AMOUNTS))
                row = session.execute(
                    text(
                        '''SELECT total_projected_gm_pct, cm_pct, total_cost
                           FROM pt.version_financial_result WHERE version_id=:v''',
                    ),
                    {'v': str(version_id)},
                ).mappings().one()
                print(
                    'insert_ok',
                    f"gm={row['total_projected_gm_pct']}",
                    f"cm={row['cm_pct']}",
                    f"total_cost={row['total_cost']}",
                )
        except Exception as exc:
            print(f'insert_failed exc={type(exc).__name__} message={exc}', file=sys.stderr)
            return 1
        finally:
            outer.rollback()
            print('transaction_rolled_back (no durable changes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())