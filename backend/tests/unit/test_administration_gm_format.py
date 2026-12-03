"""Approval Policy display formatting from SQL governance bands."""
from decimal import Decimal

from price_track.policies.governance_band import normalize_governance_band
from price_track.services.administration import AdministrationService


def test_gm_min_exclusive_formats_as_greater_than_fifty():
    band = {
        'revenue_min': Decimal('250000'),
        'revenue_max': Decimal('1000000'),
        'gm_min': Decimal('0.5'),
        'gm_max': None,
        'gm_min_inclusive': False,
        'gm_max_inclusive': None,
        'min_inclusive': True,
        'max_inclusive': True,
    }
    normalized = normalize_governance_band(band)
    assert AdministrationService._format_gm_band(normalized) == 'GM > 50%'


def test_gm_max_inclusive_formats_as_less_or_equal_fifty():
    band = {
        'revenue_min': Decimal('250000'),
        'revenue_max': Decimal('1000000'),
        'gm_min': None,
        'gm_max': Decimal('0.5'),
        'gm_min_inclusive': None,
        'gm_max_inclusive': True,
        'min_inclusive': True,
        'max_inclusive': True,
    }
    normalized = normalize_governance_band(band)
    assert AdministrationService._format_gm_band(normalized) == 'GM ≤ 50%'


def test_gm_inclusive_flags_preserve_explicit_false():
    band = {
        'gm_min': Decimal('0.5'),
        'gm_min_inclusive': 0,
    }
    normalized = normalize_governance_band(band)
    assert AdministrationService._format_gm_band(normalized) == 'GM > 50%'


def test_approver_sequence_human_labels():
    seq = AdministrationService._format_approver_sequence(['bu_head', 'sales_lead', 'evp'])
    assert seq == 'BU Head → Sales Lead → EVP'