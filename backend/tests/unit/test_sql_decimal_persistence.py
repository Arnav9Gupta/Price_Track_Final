"""Schema-aware SQL Decimal normalization (HY104 / pyodbc bind compatibility)."""
from decimal import ROUND_HALF_UP, Decimal

import pytest
from sqlalchemy import bindparam, text

from price_track.repositories.sql_decimal_persistence import (
    PERSISTENCE_DECIMAL_ROUNDING,
    SqlDecimalColumn,
    normalize_sql_decimal,
    prepare_decimal_insert_payload,
    sqlalchemy_numeric_type,
    typed_insert_statement,
)

MONEY = SqlDecimalColumn(precision=19, scale=4)
PCT = SqlDecimalColumn(precision=11, scale=6)

LIVE_OPPORTUNITY_AMOUNTS = {
    'onshore_cost': Decimal('803360.0000000000000000'),
    'offshore_cost': Decimal('228096.0000000000000000'),
    'bench_cost': Decimal('103145.60000000000000000000'),
    'additional_cost': Decimal('3.000000000000'),
    'total_cost': Decimal('1134604.60000000000000000000'),
    'total_revenue': Decimal('1859160.0000000000000000'),
    'projected_onshore_gm_pct': Decimal('0.35'),
    'projected_offshore_gm_pct': Decimal('0.40'),
    'total_projected_gm_pct': Decimal(
        '0.318162348113233933604423503087415822199272789862088254910820',
    ),
    'cm_pct': Decimal(
        '0.389721917425073689192968867660663955764969125841778007272101',
    ),
}

EXPECTED_NORMALIZED = {
    'onshore_cost': Decimal('803360.0000'),
    'offshore_cost': Decimal('228096.0000'),
    'bench_cost': Decimal('103145.6000'),
    'additional_cost': Decimal('3.0000'),
    'total_cost': Decimal('1134604.6000'),
    'total_revenue': Decimal('1859160.0000'),
    'projected_onshore_gm_pct': Decimal('0.350000'),
    'projected_offshore_gm_pct': Decimal('0.400000'),
    'total_projected_gm_pct': Decimal('0.318162'),
    'cm_pct': Decimal('0.389722'),
}


class _Schema:
    _money = frozenset(
        {
            'onshore_cost',
            'offshore_cost',
            'bench_cost',
            'additional_cost',
            'ip_product_cost',
            'ip_product_revenue',
            'total_cost',
            'total_revenue',
        },
    )
    _pct = frozenset(
        {
            'cm_pct',
            'projected_onshore_gm_pct',
            'projected_offshore_gm_pct',
            'total_projected_gm_pct',
        },
    )

    def column_meta(self, table: str, column: str) -> dict | None:
        if column in self._money or column in self._pct:
            return {'type_name': 'decimal', 'precision': 19 if column in self._money else 11,
                    'scale': 4 if column in self._money else 6}
        return None

    def decimal_spec(self, table: str, column: str):
        if column in self._money:
            return MONEY
        if column in self._pct:
            return PCT
        return None


def test_rounding_policy_is_half_up():
    assert PERSISTENCE_DECIMAL_ROUNDING == ROUND_HALF_UP


@pytest.mark.parametrize('column,spec', [(k, MONEY) for k in LIVE_OPPORTUNITY_AMOUNTS if k in _Schema._money]
                         + [(k, PCT) for k in LIVE_OPPORTUNITY_AMOUNTS if k in _Schema._pct])
def test_live_opportunity_normalization(column, spec):
    raw = LIVE_OPPORTUNITY_AMOUNTS[column]
    got = normalize_sql_decimal(
        raw,
        spec,
        column=column,
        table='pt.version_financial_result',
    )
    assert got == EXPECTED_NORMALIZED[column]


def test_prepare_payload_live_opportunity():
    payload = dict(LIVE_OPPORTUNITY_AMOUNTS)
    payload['version_id'] = '00000000-0000-0000-0000-000000000001'
    prepared, diag = prepare_decimal_insert_payload(_Schema(), 'version_financial_result', payload)
    for key in LIVE_OPPORTUNITY_AMOUNTS:
        assert prepared[key] == EXPECTED_NORMALIZED[key]
    assert len(diag) == len(LIVE_OPPORTUNITY_AMOUNTS)
    assert all(item['destination_precision'] in (19, 11) for item in diag)


def test_negative_gm_and_cm_persist():
    raw = Decimal('-0.123456789')
    assert normalize_sql_decimal(raw, PCT, column='total_projected_gm_pct', table='pt.version_financial_result') == Decimal(
        '-0.123457',
    )


def test_zero_values():
    assert normalize_sql_decimal(Decimal('0'), MONEY, column='total_cost', table='pt.version_financial_result') == Decimal(
        '0.0000',
    )


def test_overflow_rejected():
    too_large = Decimal('1' + '0' * 16)
    with pytest.raises(ValueError, match='does not fit NUMERIC'):
        normalize_sql_decimal(too_large, MONEY, column='total_cost', table='pt.version_financial_result')


def test_nan_and_infinity_rejected():
    with pytest.raises(ValueError, match='non-finite'):
        normalize_sql_decimal(Decimal('NaN'), PCT, column='cm_pct', table='pt.version_financial_result')
    with pytest.raises(ValueError, match='non-finite'):
        normalize_sql_decimal(Decimal('Infinity'), PCT, column='cm_pct', table='pt.version_financial_result')


def test_rounding_boundary_half_up():
    assert normalize_sql_decimal(
        Decimal('0.3181625'),
        PCT,
        column='total_projected_gm_pct',
        table='pt.version_financial_result',
    ) == Decimal('0.318163')


def test_typed_insert_binds_explicit_numeric():
    numeric_type = sqlalchemy_numeric_type(MONEY)
    assert numeric_type.precision == 19
    assert numeric_type.scale == 4
    assert bindparam('total_cost', type_=numeric_type).type.asdecimal is True
    stmt = typed_insert_statement(
        'pt.version_financial_result',
        {'total_cost': Decimal('1134604.6000')},
        _Schema(),
        'version_financial_result',
    )
    assert 'INSERT INTO pt.version_financial_result' in str(stmt)


def test_governance_precision_preserved_outside_normalization():
    raw_gm = LIVE_OPPORTUNITY_AMOUNTS['total_projected_gm_pct']
    assert raw_gm != EXPECTED_NORMALIZED['total_projected_gm_pct']
    assert len(str(raw_gm).split('.')[-1]) > 6