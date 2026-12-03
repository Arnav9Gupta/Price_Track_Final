from decimal import Decimal

from price_track.policies.governance_band import inclusive_bit, normalize_governance_band
from price_track.services.administration import AdministrationService


def test_inclusive_bit_preserves_sql_zero_as_exclusive():
    assert inclusive_bit(0, True) is False
    assert inclusive_bit(1, False) is True
    assert inclusive_bit(False, True) is False
    assert inclusive_bit('0', True) is False


def test_approval_policy_api_row_gm_conditions():
    middle_high = normalize_governance_band(
        {
            'gm_min': Decimal('0.5'),
            'gm_min_inclusive': 0,
        },
    )
    middle_low = normalize_governance_band(
        {
            'gm_max': Decimal('0.5'),
            'gm_max_inclusive': 1,
        },
    )
    assert AdministrationService._format_gm_band(middle_high) == 'GM > 50%'
    assert AdministrationService._format_gm_band(middle_low) == 'GM ≤ 50%'