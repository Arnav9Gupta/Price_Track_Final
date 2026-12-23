"""Resource persistence logs SQL failures without exposing details to clients."""
import logging
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from price_track.services.resources import ResourceService


class _Session:
    def __init__(self):
        self.info: dict = {}
        self._in_txn = False

    def scalar(self, sql, params=None):
        text = str(sql)
        if 'DB_NAME' in text:
            return 'PriceTrack_Dev'
        if 'OBJECT_ID' in text or 'COL_LENGTH' in text:
            return 1
        if 'COUNT(*)' in text:
            return 1
        if 'cost_per_hour' in text:
            return Decimal('52')
        if 'price_per_hour' in text:
            return Decimal('98')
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
            finally:
                self._in_txn = False

        return cm()


class _Repo:
    def __init__(self):
        self.draft_row = {
            'draft_id': str(uuid4()),
            'draft_status': 'Editable',
            'currency_code': 'USD',
            'created_by': str(uuid4()),
        }

    def draft(self, case_id, write=False):
        return dict(self.draft_row)

    def insert(self, row):
        raise SQLAlchemyError(
            'insert failed',
            None,
            ('42000', '[42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]String or binary data would be truncated (8152)'),
        )

    def touch(self, draft_id):
        return None


class _CaseAccess:
    def authorize(self, *args, **kwargs):
        return None


def _create_payload():
    from price_track.schemas.resources import ResourceCreate

    return ResourceCreate(
        delivery_side='Offshore',
        category_snapshot='BI',
        role_ref='Lead Analyst',
        experience_snapshot='3-5 yrs',
        people='2',
        months='6',
        billability_pct='1',
        unused_capacity_covered=False,
        effective_cost_rate='52',
        effective_price_rate='98',
        rate_currency='USD',
    )


def test_mutate_logs_sqlalchemy_and_returns_generic_503(caplog):
    caplog.set_level(logging.ERROR, logger='price_track.resources')
    case_id = uuid4()
    repo = _Repo()
    svc = ResourceService(
        _Session(),
        SimpleNamespace(user_id=uuid4(), email='test@example.com'),
        repository=repo,
        case_access=_CaseAccess(),
    )
    with pytest.raises(HTTPException) as exc:
        svc.mutate(
            case_id,
            'create',
            payload=_create_payload(),
            request_id='corr-resource-503',
        )
    assert exc.value.status_code == 503
    assert exc.value.detail == 'Resource database operation unavailable'
    assert any('resource_sql_failure' in rec.message for rec in caplog.records)
    assert any('Failed resource operation' in rec.message for rec in caplog.records)
    assert any('persistence_phase=resource_insert' in rec.message for rec in caplog.records)
    assert any('request_id=corr-resource-503' in rec.message for rec in caplog.records)
    assert not any('password' in rec.message.lower() for rec in caplog.records)


def test_mutate_logs_integrity_and_returns_generic_409(caplog):
    caplog.set_level(logging.ERROR, logger='price_track.resources')
    case_id = uuid4()

    class _IntegrityRepo(_Repo):
        def insert(self, row):
            raise IntegrityError(
                'stmt',
                {},
                Exception(
                    "Cannot insert the value NULL into column 'role_ref', table 'PriceTrack_Dev.pt.draft_resource'; "
                    'column does not allow nulls. INSERT fails.',
                ),
            )

    svc = ResourceService(
        _Session(),
        SimpleNamespace(user_id=uuid4(), email='test@example.com'),
        repository=_IntegrityRepo(),
        case_access=_CaseAccess(),
    )
    with pytest.raises(HTTPException) as exc:
        svc.mutate(case_id, 'create', payload=_create_payload(), request_id='corr-resource-409')
    assert exc.value.status_code == 409
    assert exc.value.detail == 'Resource operation conflicts with related records'
    assert any('resource_sql_failure' in rec.message for rec in caplog.records)
    assert any(
        'approval_submit_integrity_failure' in rec.message or 'null_column' in rec.message
        for rec in caplog.records
    )