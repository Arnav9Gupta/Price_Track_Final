"""Rollback-only ODBC bind probe for pt.version_financial_result (PriceTrack_Dev)."""
import os
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.repositories.approval_persistence_schema import ApprovalPersistenceSchema
from price_track.repositories.approval_writes import ApprovalWriteRepository

pytestmark = pytest.mark.integration_sql

OPT_IN = {
    'RUN_VFR_DECIMAL_BIND_TEST': '1',
    'VFR_DECIMAL_BIND_ROLLBACK_APPROVED': 'YES',
}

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


@pytest.fixture
def dev_session():
    for name, value in OPT_IN.items():
        if os.getenv(name) != value:
            pytest.skip(f'{name}={value!r} required for live ODBC probe')
    cfg = get_settings()
    if not (
        cfg.app_env == 'development'
        and cfg.price_track_database == 'PriceTrack_Dev'
        and cfg.sql_server_host.lower() in ('localhost', '127.0.0.1', '.', '(local)')
    ):
        pytest.skip('Local PriceTrack_Dev only')
    db = create_connections(cfg)
    with db.price_engine.connect() as conn:
        if conn.scalar(text('SELECT DB_NAME()')) != 'PriceTrack_Dev':
            pytest.skip('Wrong database')
        txn = conn.begin()
        try:
            with Session(bind=conn, join_transaction_mode='create_savepoint') as session:
                yield session
        finally:
            txn.rollback()


def test_version_financial_result_insert_live_decimals_no_hy104(dev_session):
    version_id = dev_session.scalar(
        text(
            '''SELECT TOP (1) pv.version_id
               FROM pt.pricing_version AS pv
               WHERE pv.version_status = N'Provisional'
                 AND NOT EXISTS (
                     SELECT 1 FROM pt.version_financial_result AS fr WHERE fr.version_id = pv.version_id
                 )
               ORDER BY pv.captured_at DESC''',
        ),
    )
    if version_id is None:
        pytest.skip('No provisional version without financial result')
    version_id = version_id if isinstance(version_id, type(uuid4())) else version_id
    repo = ApprovalWriteRepository(dev_session)
    schema = ApprovalPersistenceSchema(dev_session)
    assert schema.decimal_spec('version_financial_result', 'total_projected_gm_pct').scale == 6
    repo.insert_version_financial_result(version_id=version_id, amounts=dict(LIVE_AMOUNTS))
    row = dev_session.execute(
        text(
            '''SELECT total_projected_gm_pct, cm_pct, total_cost
               FROM pt.version_financial_result WHERE version_id=:v''',
        ),
        {'v': str(version_id)},
    ).mappings().one()
    assert row['total_projected_gm_pct'] == Decimal('0.318162')
    assert row['cm_pct'] == Decimal('0.389722')
    assert row['total_cost'] == Decimal('1134604.6000')
    # Session fixture rolls back outer transaction — no durable rows.