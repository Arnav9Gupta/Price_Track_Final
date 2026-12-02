"""Legacy UUID governance bands infer GM inclusivity without band_id string heuristics."""
from decimal import Decimal

from price_track.services.approval_submission import _normalize_governance_bands
from price_track.services.governance import select_band


def _bands():
    base = dict(
        revenue_min=None,
        revenue_max=None,
        gm_min=None,
        gm_max=None,
        min_inclusive=True,
        max_inclusive=True,
    )
    return _normalize_governance_bands(
        [
            dict(
                base,
                band_id='47E63857-5170-41EE-8F9D-46C9E263AE3F',
                revenue_max=Decimal('250000'),
                max_inclusive=False,
            ),
            dict(
                base,
                band_id='858CFD4B-BB20-4C26-A553-9D2BC4DE3AA6',
                revenue_min=Decimal('250000'),
                revenue_max=Decimal('1000000'),
                gm_min=Decimal('0.5'),
            ),
            dict(
                base,
                band_id='9C6F313A-F59C-4C10-B190-CE2445679809',
                revenue_min=Decimal('250000'),
                revenue_max=Decimal('1000000'),
                gm_max=Decimal('0.5'),
            ),
            dict(
                base,
                band_id='8A1DD2AA-A7B8-47D1-B5AA-5E56E47789D2',
                revenue_min=Decimal('1000000'),
                min_inclusive=False,
            ),
        ],
    )


def test_uuid_bands_resolve_gm_fifty_exactly_to_evp_route():
    bands = _bands()
    assert select_band(bands, '500000', '0.5001')['band_id'] == '858CFD4B-BB20-4C26-A553-9D2BC4DE3AA6'
    assert select_band(bands, '500000', '0.5')['band_id'] == '9C6F313A-F59C-4C10-B190-CE2445679809'
    assert select_band(bands, '500000', '0.4999')['band_id'] == '9C6F313A-F59C-4C10-B190-CE2445679809'


def test_opportunity_value_boundaries():
    bands = _bands()
    assert select_band(bands, '249999', '0.6')['band_id'] == '47E63857-5170-41EE-8F9D-46C9E263AE3F'
    assert select_band(bands, '250000', '0.6')['band_id'] == '858CFD4B-BB20-4C26-A553-9D2BC4DE3AA6'
    assert select_band(bands, '1000000', '0.6')['band_id'] == '858CFD4B-BB20-4C26-A553-9D2BC4DE3AA6'
    assert select_band(bands, '1000001', '0.6')['band_id'] == '8A1DD2AA-A7B8-47D1-B5AA-5E56E47789D2'