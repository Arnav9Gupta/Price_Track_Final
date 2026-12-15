"""Regression: version_financial_result INSERT includes mandatory calculated_at."""
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from price_track.repositories.approval_writes import ApprovalWriteRepository


class _Schema:
    from price_track.repositories.sql_decimal_persistence import SqlDecimalColumn

    _money = SqlDecimalColumn(19, 4)

    def __init__(self, columns: dict[str, dict]):
        self._columns = columns

    def column_exists(self, table: str, column: str) -> bool:
        return column in self._columns

    def column_meta(self, table: str, column: str) -> dict | None:
        return self._columns.get(column)

    def decimal_spec(self, table: str, column: str):
        meta = self.column_meta(table, column)
        if not meta or meta.get('type_name') != 'decimal':
            return None
        return self._money

    def validate_insert_payload(self, table: str, payload: dict) -> None:
        for name, meta in self._columns.items():
            if not meta['nullable'] and not meta.get('has_default'):
                if payload.get(name) is None:
                    raise ValueError(f'{table} insert missing required NOT NULL columns: {name}')


class _Session:
    def __init__(self):
        self.last_sql = None
        self.last_params = None
        self._object_id = 99

    def scalar(self, sql, params=None):
        if 'OBJECT_ID' in str(sql):
            return self._object_id
        return None

    def execute(self, sql, params=None):
        self.last_sql = str(sql)
        self.last_params = params
        return None


def test_insert_version_financial_result_sets_calculated_at():
    session = _Session()
    repo = ApprovalWriteRepository(session)
    repo._schema = _Schema(
        {
            'version_id': {'nullable': False},
            'onshore_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'offshore_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'bench_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'additional_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'total_cost': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'total_revenue': {'nullable': False, 'type_name': 'decimal', 'precision': 19, 'scale': 4},
            'calculated_at': {'nullable': False, 'type_name': 'datetime2'},
            'total_projected_gm_pct': {'nullable': True, 'type_name': 'decimal', 'precision': 11, 'scale': 6},
        },
    )
    ts = datetime(2026, 12, 14, 10, 30, tzinfo=timezone.utc)
    repo.insert_version_financial_result(
        version_id=uuid4(),
        amounts={
            'onshore_cost': Decimal('1'),
            'offshore_cost': Decimal('2'),
            'bench_cost': Decimal('3'),
            'additional_cost': Decimal('4'),
            'total_cost': Decimal('10'),
            'total_revenue': Decimal('20'),
        },
        calculated_at=ts,
    )
    assert 'calculated_at' in session.last_params
    assert session.last_params['calculated_at'] == datetime(2026, 12, 14, 10, 30)
    assert 'calculated_at' in session.last_sql


def test_insert_rejects_missing_required_amount():
    session = _Session()
    repo = ApprovalWriteRepository(session)
    repo._schema = _Schema(
        {
            'version_id': {'nullable': False},
            'total_cost': {'nullable': False},
            'calculated_at': {'nullable': False},
        },
    )
    with pytest.raises(ValueError, match='total_cost'):
        repo.insert_version_financial_result(
            version_id=uuid4(),
            amounts={'onshore_cost': Decimal('1')},
        )