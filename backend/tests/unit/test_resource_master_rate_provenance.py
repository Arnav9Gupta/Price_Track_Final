"""Pricing Master provenance on draft resource create/PATCH — server-side validation only."""
from decimal import Decimal

import pytest
from fastapi import HTTPException

from price_track.services.resources import _merge_master_rate_provenance


class _MasterSession:
    def scalar(self, sql, params=None):
        text = str(sql)
        if 'OBJECT_ID' in text:
            return 1
        if 'COUNT(*)' in text:
            return 1
        if 'COL_LENGTH' in text:
            return 1
        if 'cost_per_hour' in text:
            return Decimal('22')
        if 'price_per_hour' in text:
            return Decimal('46.2')
        return None


def _base_stored():
    return {
        'delivery_side': 'Offshore',
        'category_snapshot': 'Analytics',
        'role_ref': 'Senior Analyst',
        'experience_snapshot': '3-5 yrs',
        'rate_source_ref': None,
        'location_type': None,
        'effective_cost_rate': None,
        'effective_price_rate': None,
    }


def test_merge_master_rate_provenance_sets_source_ref_when_rates_match_master():
    session = _MasterSession()
    stored = _base_stored()
    changes = {
        'effective_cost_rate': Decimal('22'),
        'effective_price_rate': Decimal('46.2'),
    }
    merged = _merge_master_rate_provenance(session, stored, changes)
    assert merged.get('rate_source_ref') == 'Pricing Master'
    assert merged.get('location_type') == 'Offshore'
    assert merged.get('effective_cost_rate') == Decimal('22')


def test_merge_master_rate_provenance_rejects_false_client_pricing_master_claim():
    session = _MasterSession()
    stored = _base_stored()
    with pytest.raises(HTTPException) as exc:
        _merge_master_rate_provenance(
            session,
            stored,
            {
                'effective_cost_rate': Decimal('30'),
                'effective_price_rate': Decimal('70'),
                'rate_source_ref': 'Pricing Master',
            },
        )
    assert exc.value.status_code == 422


def test_merge_master_rate_provenance_accepts_client_claim_only_when_rates_match_master():
    session = _MasterSession()
    stored = _base_stored()
    changes = {
        'effective_cost_rate': Decimal('22'),
        'effective_price_rate': Decimal('46.2'),
        'rate_source_ref': 'Pricing Master',
    }
    merged = _merge_master_rate_provenance(session, stored, changes)
    assert merged.get('rate_source_ref') == 'Pricing Master'


def test_merge_master_rate_provenance_rejects_manual_cost_override():
    session = _MasterSession()
    stored = {
        **_base_stored(),
        'rate_source_ref': 'Pricing Master',
        'effective_cost_rate': Decimal('22'),
        'effective_price_rate': Decimal('46.2'),
    }
    with pytest.raises(HTTPException):
        _merge_master_rate_provenance(
            session,
            stored,
            {
                'effective_cost_rate': Decimal('25'),
                'effective_price_rate': Decimal('50'),
            },
        )


def test_merge_master_rate_provenance_does_not_fabricate_rates_without_master():
    session = _MasterSession()

    class _EmptyMaster(_MasterSession):
        def scalar(self, sql, params=None):
            if 'COUNT(*)' in str(sql):
                return 0
            if 'cost_per_hour' in str(sql) or 'price_per_hour' in str(sql):
                return None
            return super().scalar(sql, params)

    stored = _base_stored()
    with pytest.raises(HTTPException) as exc:
        _merge_master_rate_provenance(
            _EmptyMaster(),
            stored,
            {
                'effective_cost_rate': Decimal('22'),
                'effective_price_rate': Decimal('46.2'),
            },
        )
    assert exc.value.status_code == 422