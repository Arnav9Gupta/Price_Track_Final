"""pt.scenario_result DECIMAL bind normalization (SQL Server / pyodbc HY104)."""
from __future__ import annotations

from decimal import Decimal

from price_track.repositories.sql_decimal_persistence import (
    SqlDecimalColumn,
    normalize_sql_decimal,
    prepare_decimal_insert_payload,
    sqlalchemy_numeric_type,
)

SCENARIO_RESULT_FQ = 'pt.scenario_result'
TABLE_KEY = 'scenario_result'

MONEY_19_4 = SqlDecimalColumn(precision=19, scale=4)
PCT_11_6 = SqlDecimalColumn(precision=11, scale=6)
PCT_7_4 = SqlDecimalColumn(precision=7, scale=4)
HOURS_9_2 = SqlDecimalColumn(precision=9, scale=2)
RATIO_19_6 = SqlDecimalColumn(precision=19, scale=6)

SCENARIO_RESULT_DECIMAL_SPECS: dict[str, SqlDecimalColumn] = {
    'total_cost': MONEY_19_4,
    'total_revenue': MONEY_19_4,
    'cm_pct': PCT_11_6,
    'projected_gm_pct': PCT_11_6,
    'bench_loading_pct': PCT_7_4,
    'discount_pct': PCT_7_4,
    'hours_per_month': HOURS_9_2,
    'cola_fraction_snapshot': RATIO_19_6,
    'onshore_gm_ratio_snapshot': RATIO_19_6,
    'offshore_gm_ratio_snapshot': RATIO_19_6,
    'overall_gm_ratio_snapshot': RATIO_19_6,
}

ASSUMPTION_INSERT_COLUMNS = frozenset({'hours_per_month', 'bench_loading_pct', 'discount_pct'})
CALCULATED_TOTAL_COLUMNS = frozenset({'total_cost', 'total_revenue', 'cm_pct', 'projected_gm_pct'})
SNAPSHOT_COLUMNS = frozenset(
    {
        'cola_fraction_snapshot',
        'onshore_gm_ratio_snapshot',
        'offshore_gm_ratio_snapshot',
        'overall_gm_ratio_snapshot',
    },
)


class ScenarioResultDecimalSchema:
    def column_meta(self, table: str, column: str) -> dict | None:
        spec = self.decimal_spec(table, column)
        if spec is None:
            return None
        return {'type_name': 'decimal', 'precision': spec.precision, 'scale': spec.scale}

    def decimal_spec(self, table: str, column: str) -> SqlDecimalColumn | None:
        if table != TABLE_KEY:
            return None
        return SCENARIO_RESULT_DECIMAL_SPECS.get(column)


_SCHEMA = ScenarioResultDecimalSchema()


def normalize_scenario_result_payload(payload: dict) -> dict:
    """Quantize DECIMAL columns to destination precision/scale; preserve NULLs."""
    prepared, _diag = prepare_decimal_insert_payload(_SCHEMA, TABLE_KEY, dict(payload))
    return prepared


def _bindparams_for_columns(columns: tuple[str, ...]):
    from sqlalchemy import bindparam

    params = []
    for name in columns:
        spec = SCENARIO_RESULT_DECIMAL_SPECS.get(name)
        if spec is not None:
            params.append(bindparam(name, type_=sqlalchemy_numeric_type(spec)))
    return params


def typed_scenario_result_update(
    set_columns: tuple[str, ...],
    *,
    scenario_id_key: str = 's',
    trailing_sql: str = '',
):
    from sqlalchemy import bindparam, text

    assigns = ','.join(f'{c}=:{c}' for c in set_columns)
    if trailing_sql:
        assigns = f'{assigns},{trailing_sql}'
    stmt = text(
        f'UPDATE {SCENARIO_RESULT_FQ} SET {assigns} WHERE scenario_id=:{scenario_id_key}',
    )
    bind_params = _bindparams_for_columns(set_columns)
    bind_params.append(bindparam(scenario_id_key))
    return stmt.bindparams(*bind_params)


def _coerce_decimal(value) -> Decimal:
    try:
        return value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception as exc:
        raise ValueError(f'invalid decimal input {value!r}') from exc


def prepare_assumption_binds(assumptions: dict) -> dict:
    """Normalize scenario_result assumption DECIMAL columns; preserve NULL discount."""
    out = dict(assumptions)
    for col in ASSUMPTION_INSERT_COLUMNS:
        val = out.get(col)
        if val is None:
            continue
        out[col] = normalize_sql_decimal(
            _coerce_decimal(val),
            SCENARIO_RESULT_DECIMAL_SPECS[col],
            column=col,
            table=SCENARIO_RESULT_FQ,
        )
    return out


def prepare_calculated_totals_binds(
    *,
    total_cost,
    total_revenue,
    cm_pct,
    projected_gm_pct,
    scenario_id,
) -> dict:
    raw = {
        'total_cost': total_cost,
        'total_revenue': total_revenue,
        'cm_pct': cm_pct,
        'projected_gm_pct': projected_gm_pct,
    }
    binds: dict = {'s': str(scenario_id)}
    for col in CALCULATED_TOTAL_COLUMNS:
        val = raw.get(col)
        if val is None:
            binds[col] = None
            continue
        binds[col] = normalize_sql_decimal(
            _coerce_decimal(val),
            SCENARIO_RESULT_DECIMAL_SPECS[col],
            column=col,
            table=SCENARIO_RESULT_FQ,
        )
    return binds


def prepare_snapshot_binds(snapshot: dict) -> dict:
    out = dict(snapshot)
    for col in SNAPSHOT_COLUMNS:
        val = out.get(col)
        if val is None:
            continue
        out[col] = normalize_sql_decimal(
            _coerce_decimal(val),
            SCENARIO_RESULT_DECIMAL_SPECS[col],
            column=col,
            table=SCENARIO_RESULT_FQ,
        )
    return out


def normalize_working_draft_assumptions(assumptions: dict) -> dict:
    """Apply working_draft DECIMAL scales for Apply financial assumptions."""
    out = dict(assumptions)
    fq_table = 'pt.working_draft'
    for col in ASSUMPTION_INSERT_COLUMNS:
        val = out.get(col)
        if val is None:
            continue
        out[col] = normalize_sql_decimal(
            _coerce_decimal(val),
            SCENARIO_RESULT_DECIMAL_SPECS[col],
            column=col,
            table=fq_table,
        )
    return out


# Live Save Scenario traceback values (PriceTrack_Dev HY104).
LIVE_STAGING_NORMALIZATION_EXAMPLES = {
    'total_cost': (Decimal('258884.0000000'), Decimal('258884.0000')),
    'total_revenue': (Decimal('437760.000'), Decimal('437760.0000')),
    'cm_pct': (
        Decimal('0.408616593567251461988304093567251461988304093567251461988304'),
        Decimal('0.408617'),
    ),
    'projected_gm_pct': (
        Decimal('0.320417519078947368421052631578947368421052631578947368421053'),
        Decimal('0.320418'),
    ),
}