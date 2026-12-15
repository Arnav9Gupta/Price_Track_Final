"""Financial result INSERT failure must not commit orphaned promotion (price_transaction)."""
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.transactions import price_transaction
from price_track.repositories.approval_writes import ApprovalWriteRepository


class _Schema:
    from price_track.repositories.sql_decimal_persistence import SqlDecimalColumn

    _money = SqlDecimalColumn(19, 4)

    def column_exists(self, table: str, column: str) -> bool:
        return column in {
            'version_id',
            'onshore_cost',
            'total_cost',
            'calculated_at',
        }

    def column_meta(self, table: str, column: str):
        if column in ('onshore_cost', 'total_cost'):
            return {'type_name': 'decimal', 'precision': 19, 'scale': 4, 'nullable': False}
        if column == 'calculated_at':
            return {'type_name': 'datetime2', 'nullable': False}
        return {'type_name': 'uniqueidentifier', 'nullable': False}

    def decimal_spec(self, table: str, column: str):
        if column in ('onshore_cost', 'total_cost'):
            return self._money
        return None

    def validate_insert_payload(self, table: str, payload: dict) -> None:
        pass


class _Session:
    def __init__(self):
        self.executed = 0
        self.rolled_back = False
        self.committed = False
        self._object_id = 1
        self._in_txn = False

    def scalar(self, sql, params=None):
        if 'OBJECT_ID' in str(sql):
            return self._object_id
        return None

    def in_transaction(self):
        return self._in_txn

    def begin(self):
        from contextlib import contextmanager

        @contextmanager
        def cm():
            self._in_txn = True
            try:
                yield self
            except BaseException:
                self.rollback()
                raise
            else:
                self.commit()
            finally:
                self._in_txn = False

        return cm()

    def execute(self, sql, params=None):
        self.executed += 1
        raise SQLAlchemyError('simulated HY104 bind failure')

    def rollback(self):
        self.rolled_back = True
        self._in_txn = False

    def commit(self):
        self.committed = True


def test_financial_insert_failure_rolls_back_price_transaction():
    session = _Session()
    repo = ApprovalWriteRepository(session)
    repo._schema = _Schema()
    with pytest.raises(SQLAlchemyError):
        with price_transaction(session):
            repo.insert_version_financial_result(
                version_id=uuid4(),
                amounts={
                    'onshore_cost': Decimal('1'),
                    'total_cost': Decimal('1'),
                },
            )
    assert session.rolled_back is True
    assert session.committed is False