from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from price_track.repositories.cola_rules import ColaRuleRepository, DEFAULT_REGION_REFS


@pytest.mark.parametrize(
    ('case_region', 'expected'),
    [
        ('India', 'India'),
        ('US', 'US'),
        ('United States', 'US'),
        ('LatAm', 'LatAm'),
        ('São Paulo', 'LatAm'),
        ('APAC', 'APAC'),
        ('Asia Pacific', 'APAC'),
        ('Europe', 'Europe'),
        ('EMEA', 'Europe'),
        ('North America', 'North America'),
        ('Americas', 'North America'),
        (None, None),
        ('  ', None),
    ],
)
def test_map_case_region_to_ref(case_region, expected):
    assert ColaRuleRepository.map_case_region_to_ref(case_region) == expected


def test_save_active_pct_rejects_unknown_region():
    session = SimpleNamespace(
        execute=lambda *_a, **_k: SimpleNamespace(scalars=lambda: iter(())),
    )
    repo = ColaRuleRepository(session)
    with pytest.raises(ValueError, match='Unknown region'):
        repo.save_active_pct('EMEA', Decimal('5'), uuid4())


def test_default_region_refs_cover_admin_grid():
    for region in ('APAC', 'India', 'US', 'LatAm', 'Europe', 'North America'):
        assert region in DEFAULT_REGION_REFS