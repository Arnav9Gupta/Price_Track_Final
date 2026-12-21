"""Resource INSERT bind parameters include every COLUMNS key, including rate_source_ref."""
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.repositories.resources import COLUMNS, ResourceRepository, bind_params_for_insert
from price_track.schemas.resources import ResourceCreate, ResourcePatch
from price_track.services.resources import ResourceService


class CaptureSession:
    def __init__(self, *, master_cost=None, master_price=None, stored=None):
        self.info = {}
        self._in_txn = False
        self.master_cost = master_cost
        self.master_price = master_price
        self.insert_params = None
        self.update_params = None
        self.draft_id = uuid4()
        self.created_by = uuid4()
        self.stored = stored

    def in_transaction(self):
        return self._in_txn

    def begin(self):
        @contextmanager
        def cm():
            self._in_txn = True
            try:
                yield self
            finally:
                self._in_txn = False

        return cm()

    def scalar(self, sql, params=None):
        text = str(sql)
        if 'DB_NAME' in text:
            return 'PriceTrack_Dev'
        if 'OBJECT_ID' in text or 'COL_LENGTH' in text:
            return 1
        if 'cost_per_hour' in text:
            return self.master_cost
        if 'price_per_hour' in text:
            return self.master_price
        return None

    def execute(self, sql, params=None):
        text = str(sql)

        class _Result:
            def __init__(self, row):
                self._row = row

            def mappings(self):
                return self

            def first(self):
                return self._row

        if 'FROM pt.working_draft' in text:
            return _Result(
                {
                    'draft_id': self.draft_id,
                    'draft_status': 'Editable',
                    'currency_code': 'USD',
                    'created_by': self.created_by,
                }
            )
        if 'INSERT INTO pt.draft_resource' in text:
            self.insert_params = dict(params)
            return _Result(None)
        if text.strip().startswith('UPDATE pt.draft_resource'):
            self.update_params = dict(params)
            return _Result(None)
        if 'UPDATE pt.working_draft SET updated_at' in text:
            return _Result(None)
        if 'FROM pt.draft_resource' in text and 'draft_resource_id' in text:
            return _Result(self.stored)
        return _Result(None)


def _create(**extra):
    payload = dict(
        delivery_side='Offshore',
        category_snapshot='BI',
        role_ref='Lead Analyst',
        experience_snapshot='3-5 yrs',
        people='2',
        months='6',
        billability_pct='1',
        unused_capacity_covered=False,
        rate_currency='USD',
    )
    payload.update(extra)
    return ResourceCreate(**payload)


def _service(session):
    return ResourceService(
        session,
        SimpleNamespace(user_id=session.created_by, email='est@example.com'),
        ResourceRepository(session),
    )


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_create_manual_rates_binds_null_rate_source_ref(_costs):
    session = CaptureSession()
    _service(session).mutate(
        uuid4(),
        'create',
        payload=_create(effective_cost_rate='20', effective_price_rate='35'),
    )
    params = session.insert_params
    assert params is not None
    assert set(params) == set(COLUMNS)
    assert params['rate_source_ref'] is None
    assert params['effective_cost_rate'] == Decimal('20')
    assert params['effective_price_rate'] == Decimal('35')
    assert params['rate_currency'] == 'USD'
    assert params['unused_capacity_covered'] is False


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_create_matching_master_rates_sets_pricing_master(_costs):
    session = CaptureSession(master_cost=Decimal('52'), master_price=Decimal('98'))
    _service(session).mutate(
        uuid4(),
        'create',
        payload=_create(effective_cost_rate='52', effective_price_rate='98'),
    )
    params = session.insert_params
    assert set(params) == set(COLUMNS)
    assert params['rate_source_ref'] == 'Pricing Master'


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_create_without_client_rate_source_ref_still_binds_key(_costs):
    session = CaptureSession()
    payload = _create(effective_cost_rate='20', effective_price_rate='35')
    assert 'rate_source_ref' not in payload.model_fields_set or payload.rate_source_ref is None
    _service(session).mutate(uuid4(), 'create', payload=payload)
    assert 'rate_source_ref' in session.insert_params
    assert session.insert_params['rate_source_ref'] is None


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_create_false_client_pricing_master_is_not_persisted(_costs):
    session = CaptureSession(master_cost=Decimal('52'), master_price=Decimal('98'))
    _service(session).mutate(
        uuid4(),
        'create',
        payload=_create(
            effective_cost_rate='20',
            effective_price_rate='35',
            rate_source_ref='Pricing Master',
        ),
    )
    assert session.insert_params['rate_source_ref'] is None


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_create_no_matching_master_does_not_fabricate_provenance(_costs):
    session = CaptureSession(master_cost=None, master_price=None)
    _service(session).mutate(
        uuid4(),
        'create',
        payload=_create(effective_cost_rate='52', effective_price_rate='98'),
    )
    assert session.insert_params['rate_source_ref'] is None
    assert session.insert_params['effective_cost_rate'] == Decimal('52')


def test_bind_params_for_insert_rejects_missing_rate_source_ref_key():
    row = {c: None for c in COLUMNS}
    row.update(
        {
            'draft_resource_id': str(uuid4()),
            'draft_id': str(uuid4()),
            'delivery_side': 'Offshore',
            'role_ref': 'Lead Analyst',
            'people': Decimal('1'),
            'months': Decimal('1'),
            'billability_pct': Decimal('1'),
            'unused_capacity_covered': False,
        }
    )
    row.pop('rate_source_ref')
    with pytest.raises(ValueError, match='rate_source_ref'):
        bind_params_for_insert(row)


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_existing_resource_rate_only_patch_does_not_send_structural_fields(_costs):
    resource_id = uuid4()
    stored = {
        'draft_resource_id': str(resource_id),
        'draft_id': str(uuid4()),
        'delivery_side': 'Offshore',
        'category_snapshot': 'Analytics',
        'role_ref': 'Senior Analyst',
        'experience_snapshot': '3-5 yrs',
        'location_type': 'Offshore',
        'people': Decimal('4'),
        'months': Decimal('6'),
        'billability_pct': Decimal('1'),
        'unused_capacity_covered': True,
        'original_cost_rate': Decimal('18'),
        'original_price_rate': Decimal('30'),
        'effective_cost_rate': None,
        'effective_price_rate': None,
        'rate_source_ref': None,
        'rate_currency': 'USD',
        'notes': 'keep notes',
    }
    session = CaptureSession(master_cost=Decimal('22'), master_price=Decimal('46.2'), stored=stored)
    session.draft_id = stored['draft_id']
    _service(session).mutate(
        uuid4(),
        'update',
        resource_id,
        ResourcePatch(effective_cost_rate='22', effective_price_rate='46.2', rate_currency='USD'),
    )
    changes = session.update_params
    assert changes is not None
    assert 'unused_capacity_covered' not in changes
    assert 'people' not in changes
    assert 'notes' not in changes
    assert 'original_cost_rate' not in changes
    assert changes['effective_cost_rate'] == Decimal('22')
    assert changes['effective_price_rate'] == Decimal('46.2')
    assert changes['rate_source_ref'] == 'Pricing Master'


@patch('price_track.security.financial_guard.FinancialGuard.apply_resource_rows', lambda self, rows: rows)
@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_incomplete_insert_row_does_not_become_sqlalchemy_503(_costs):
    session = CaptureSession()
    repo = ResourceRepository(session)

    class _BrokenRepo(ResourceRepository):
        def insert(self, row):
            row.pop('rate_source_ref', None)
            super().insert(row)

    svc = ResourceService(
        session,
        SimpleNamespace(user_id=session.created_by, email='est@example.com'),
        _BrokenRepo(session),
    )
    with pytest.raises(HTTPException) as exc:
        svc.mutate(uuid4(), 'create', payload=_create(effective_cost_rate='20', effective_price_rate='35'))
    assert exc.value.status_code == 422
    assert session.insert_params is None
