"""TC-6G-02: deterministic governance selection and ambiguity guards."""
from decimal import Decimal

import pytest
from fastapi import HTTPException

from price_track.services.governance import select_band, validate_approvers


def test_governance_route_boundaries_are_data_driven_and_ambiguous_gm_blocks():
    base = dict(revenue_min=None, revenue_max=None, gm_min=None, gm_max=None,
                min_inclusive=True, max_inclusive=True)
    bands = [
        dict(base, band_id='low', revenue_max=Decimal('250000'), max_inclusive=False),
        dict(base, band_id='middle-high', revenue_min=Decimal('250000'),
             revenue_max=Decimal('1000000'), gm_min=Decimal('.5'), gm_min_inclusive=False),
        dict(base, band_id='middle-low', revenue_min=Decimal('250000'),
             revenue_max=Decimal('1000000'), gm_max=Decimal('.5'), gm_max_inclusive=True),
        dict(base, band_id='large', revenue_min=Decimal('1000000'), min_inclusive=False),
    ]
    assert select_band(bands, '249999.99', '.2')['band_id'] == 'low'
    assert select_band(bands, '250000', '.6')['band_id'] == 'middle-high'
    assert select_band(bands, '1000000', '.3')['band_id'] == 'middle-low'
    assert select_band(bands, '1000000.01', '.3')['band_id'] == 'large'
    assert select_band(bands, '250000', '.5')['band_id'] == 'middle-low'
    assert select_band(bands, '500000', '.5001')['band_id'] == 'middle-high'
    assert select_band(bands, '500000', '.5')['band_id'] == 'middle-low'
    assert select_band(bands, '500000', '.4999')['band_id'] == 'middle-low'
    assert select_band(bands, '249999', '.5')['band_id'] == 'low'
    assert select_band(bands, '1000001', '.5')['band_id'] == 'large'
    assert select_band(bands, '500000', '0.4999')['band_id'] == 'middle-low'
    for value in (None, '-1', 'NaN'):
        with pytest.raises(HTTPException):
            select_band(bands, value, '.5')


def test_governance_roles_require_explicit_order_and_mode():
    assert len(validate_approvers([
        dict(approver_role_key='sales_lead', sequence_number=2, approval_mode='Sequential'),
        dict(approver_role_key='bu_head', sequence_number=1, approval_mode='Sequential'),
    ])) == 2
    for rows in ([], [dict(approver_role_key='Sales', sequence_number=None, approval_mode='All')],
                 [dict(approver_role_key='Sales', sequence_number=1, approval_mode=None)]):
        with pytest.raises(HTTPException) as error:
            validate_approvers(rows)
        assert error.value.status_code == 409
