"""USD rate_currency backfill for manual effective rates on USD working drafts."""
from decimal import Decimal
from uuid import uuid4

import pytest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from price_track.policies.resource_rate_currency import backfill_usd_rate_currency_for_working_draft
from price_track.schemas.resources import ResourceCreate, ResourcePatch
from price_track.services.resources import ResourceService


def test_backfill_sets_usd_when_rates_present_and_currency_missing():
    changes = {'effective_cost_rate': Decimal('66'), 'effective_price_rate': Decimal('128.70')}
    backfill_usd_rate_currency_for_working_draft(changes, draft_currency_code='USD')
    assert changes['rate_currency'] == 'USD'


def test_backfill_skips_explicit_eur():
    changes = {
        'effective_cost_rate': Decimal('66'),
        'rate_currency': 'EUR',
    }
    backfill_usd_rate_currency_for_working_draft(changes, draft_currency_code='USD')
    assert changes['rate_currency'] == 'EUR'


def test_backfill_skips_non_usd_draft_currency():
    changes = {'effective_cost_rate': Decimal('66')}
    backfill_usd_rate_currency_for_working_draft(changes, draft_currency_code='EUR')
    assert 'rate_currency' not in changes


def test_backfill_preserves_stored_non_null_currency_on_partial_patch():
    changes = {'effective_cost_rate': Decimal('70')}
    stored = {'rate_currency': 'EUR', 'effective_cost_rate': Decimal('66')}
    backfill_usd_rate_currency_for_working_draft(
        changes,
        draft_currency_code='USD',
        stored=stored,
    )
    assert 'rate_currency' not in changes


@contextmanager
def _noop_tx(_session):
    yield _session


def test_create_resource_persists_usd_rate_currency(monkeypatch):
    monkeypatch.setattr('price_track.services.resources.price_transaction', _noop_tx)
    case = uuid4()
    draft_id = uuid4()
    inserted = {}

    class Repo:
        def draft(self, case_id, write=False):
            return dict(
                draft_id=draft_id,
                created_by=uuid4(),
                draft_status='Editable',
                currency_code='USD',
            )

        def insert(self, row):
            inserted.update(row)

        def touch(self, draft):
            pass

    svc = ResourceService(
        None,
        SimpleNamespace(user_id=uuid4(), email='estimator@example.com'),
        Repo(),
        case_access=MagicMock(),
    )
    svc.case_access.authorize = MagicMock()
    guard = MagicMock()
    guard.apply_resource_rows.side_effect = lambda rows: rows
    with patch('price_track.security.financial_guard.FinancialGuard', return_value=guard):
        out = svc.mutate(
            case,
            'create',
            payload=ResourceCreate(
                delivery_side='Onshore',
                category_snapshot='Analytics',
                role_ref='Lead Analyst',
                experience_snapshot='6-9 yrs',
                people=Decimal('1'),
                months=Decimal('6'),
                billability_pct=Decimal('1'),
                unused_capacity_covered=True,
                effective_cost_rate=Decimal('66'),
                effective_price_rate=Decimal('128.70'),
            ),
        )
    assert inserted['rate_currency'] == 'USD'
    assert out['rate_currency'] == 'USD'