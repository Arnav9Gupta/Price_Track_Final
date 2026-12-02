"""Rate-only PATCH authorization for local-dev nine personas."""
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.schemas.resources import ResourcePatch
from price_track.services.case_access import CaseAccessContext, CaseAccessService
from price_track.services.resources import ResourceService


@contextmanager
def _noop_tx(_session):
    yield _session


def test_dev_persona_rate_only_patch_allowed(monkeypatch):
    monkeypatch.setattr('price_track.services.resources.price_transaction', _noop_tx)
    settings = SimpleNamespace(
        local_dev_nine_personas_case_access=True,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
    )
    monkeypatch.setattr('price_track.services.case_access.get_settings', lambda: settings)

    case = uuid4()
    draft_id = uuid4()
    resource_id = uuid4()
    stored = {
        'draft_resource_id': str(resource_id),
        'draft_id': str(draft_id),
        'delivery_side': 'Onshore',
        'category_snapshot': 'Analytics',
        'role_ref': 'Analyst',
        'experience_snapshot': '3-5 yrs',
        'location_type': None,
        'people': Decimal('2'),
        'months': Decimal('6'),
        'billability_pct': Decimal('0.8'),
        'unused_capacity_covered': True,
        'original_cost_rate': None,
        'original_price_rate': None,
        'effective_cost_rate': Decimal('55.75'),
        'effective_price_rate': Decimal('105.25'),
        'rate_source_ref': None,
        'rate_currency': None,
        'notes': None,
    }

    class Repo:
        def draft(self, case_id, write=False):
            return dict(draft_id=draft_id, created_by=uuid4(), draft_status='Editable')

        def get(self, draft, rid):
            return stored if str(rid) == str(resource_id) else None

        def update(self, draft, rid, changes):
            stored.update(changes)

        def touch(self, draft):
            pass

    access = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=uuid4(), email='ceo@example.com'),
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
    )
    svc = ResourceService(None, SimpleNamespace(user_id=uuid4(), email='ceo@example.com'), Repo(), case_access=access)
    payload = ResourcePatch(
        delivery_side='Onshore',
        category_snapshot='Analytics',
        role_ref='Analyst',
        experience_snapshot='3-5 yrs',
        people=Decimal('2'),
        months=Decimal('6'),
        billability_pct=Decimal('0.8'),
        unused_capacity_covered=True,
        effective_cost_rate=Decimal('56'),
        effective_price_rate=Decimal('105.25'),
    )
    guard = MagicMock()
    guard.apply_resource_rows.side_effect = lambda rows: rows
    with patch('price_track.security.financial_guard.FinancialGuard', return_value=guard):
        out = svc.mutate(case, 'update', resource_id, payload)
    assert out['effective_cost_rate'] == Decimal('56')


def test_dev_persona_rejects_structural_patch(monkeypatch):
    monkeypatch.setattr('price_track.services.resources.price_transaction', _noop_tx)
    settings = SimpleNamespace(
        local_dev_nine_personas_case_access=True,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
    )
    monkeypatch.setattr('price_track.services.case_access.get_settings', lambda: settings)

    case = uuid4()
    draft_id = uuid4()
    resource_id = uuid4()
    stored = {
        'draft_resource_id': str(resource_id),
        'draft_id': str(draft_id),
        'delivery_side': 'Onshore',
        'category_snapshot': 'Analytics',
        'role_ref': 'Analyst',
        'experience_snapshot': '3-5 yrs',
        'location_type': None,
        'people': Decimal('2'),
        'months': Decimal('6'),
        'billability_pct': Decimal('0.8'),
        'unused_capacity_covered': True,
        'effective_cost_rate': Decimal('55.75'),
        'effective_price_rate': Decimal('105.25'),
        'rate_currency': None,
        'notes': None,
    }

    class Repo:
        def draft(self, case_id, write=False):
            return dict(draft_id=draft_id, created_by=uuid4(), draft_status='Editable')

        def get(self, draft, rid):
            return stored

        def update(self, draft, rid, changes):
            stored.update(changes)

        def touch(self, draft):
            pass

    access = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=uuid4(), email='ceo@example.com'),
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
    )
    svc = ResourceService(None, SimpleNamespace(user_id=uuid4(), email='ceo@example.com'), Repo(), case_access=access)
    payload = ResourcePatch(
        delivery_side='Onshore',
        category_snapshot='Analytics',
        role_ref='Analyst',
        experience_snapshot='3-5 yrs',
        people=Decimal('3'),
        months=Decimal('6'),
        billability_pct=Decimal('0.8'),
        unused_capacity_covered=True,
        effective_cost_rate=Decimal('56'),
        effective_price_rate=Decimal('105.25'),
    )
    with pytest.raises(HTTPException) as err:
        svc.mutate(case, 'update', resource_id, payload)
    assert err.value.status_code == 403