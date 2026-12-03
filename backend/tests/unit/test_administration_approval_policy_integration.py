"""Approval Policy API rows from governance snapshot (version 9003 semantics)."""
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from price_track.services.administration import AdministrationService


@pytest.fixture(autouse=True)
def _admin_settings(monkeypatch):
    monkeypatch.setattr(
        'price_track.services.administration.get_settings',
        lambda: SimpleNamespace(
            project_track_database='sandbox_project-track',
            price_track_database='PriceTrack_Dev',
        ),
    )


def test_approval_policy_verified_bands_gm_operators():
    principal = SimpleNamespace(user_id=uuid4(), email='asha.verma@example.com')
    bands = [
        {
            'band_id': '1',
            'priority': 1,
            'revenue_min': None,
            'revenue_max': Decimal('250000'),
            'min_inclusive': True,
            'max_inclusive': False,
            'gm_min': None,
            'gm_max': None,
            'approver_sequence': ['sales_lead'],
        },
        {
            'band_id': '2',
            'priority': 2,
            'revenue_min': Decimal('250000'),
            'revenue_max': Decimal('1000000'),
            'min_inclusive': True,
            'max_inclusive': True,
            'gm_min': Decimal('0.5'),
            'gm_max': None,
            'gm_min_inclusive': 0,
            'gm_max_inclusive': None,
            'approver_sequence': ['bu_head', 'sales_lead'],
        },
        {
            'band_id': '3',
            'priority': 3,
            'revenue_min': Decimal('250000'),
            'revenue_max': Decimal('1000000'),
            'min_inclusive': True,
            'max_inclusive': True,
            'gm_min': None,
            'gm_max': Decimal('0.5'),
            'gm_min_inclusive': None,
            'gm_max_inclusive': 1,
            'approver_sequence': ['bu_head', 'sales_lead', 'evp'],
        },
        {
            'band_id': '4',
            'priority': 4,
            'revenue_min': Decimal('1000000'),
            'revenue_max': None,
            'min_inclusive': False,
            'max_inclusive': True,
            'gm_min': None,
            'gm_max': None,
            'approver_sequence': ['bu_head', 'sales_lead', 'evp'],
        },
    ]
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: True),
        repo=SimpleNamespace(
            governance_snapshot=lambda: {'active': True, 'versions': [{'version_number': 9003}], 'bands': bands},
        ),
    )
    payload = service.approval_policy()
    assert len(payload['verified_bands']) == 4
    assert payload['verified_bands'][1]['gm_condition'] == 'GM > 50%'
    assert payload['verified_bands'][2]['gm_condition'] == 'GM ≤ 50%'
    assert payload['verified_bands'][2]['sequence'] == 'BU Head → Sales Lead → EVP'
    assert payload['governance_active'] is True