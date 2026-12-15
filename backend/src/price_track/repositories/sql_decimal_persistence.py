"""Schema-aware Decimal normalization for SQL Server DECIMAL/NUMERIC binds (pyodbc HY104)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext

# Persistence boundary rounding (official quote display uses ROUND_HALF_UP in approved_core).
PERSISTENCE_DECIMAL_ROUNDING = ROUND_HALF_UP


@dataclass(frozen=True)
class SqlDecimalColumn:
    precision: int
    scale: int

    @property
    def quantizer(self) -> Decimal:
        return Decimal('1').scaleb(-self.scale)


def decimal_digit_tuple(value: Decimal) -> tuple[int, ...]:
    return value.as_tuple().digits


def decimal_scale(value: Decimal) -> int:
    exp = value.as_tuple().exponent
    return -exp if exp < 0 else 0


def sql_decimal_fits(value: Decimal, spec: SqlDecimalColumn) -> bool:
    if not value.is_finite():
        return False
    with localcontext() as ctx:
        ctx.prec = max(spec.precision + 4, 60)
        normalized = value.quantize(spec.quantizer, rounding=PERSISTENCE_DECIMAL_ROUNDING)
    limit = Decimal(10) ** (spec.precision - spec.scale)
    return normalized.copy_abs() < limit


def normalize_sql_decimal(
    value,
    spec: SqlDecimalColumn,
    *,
    column: str,
    table: str,
) -> Decimal:
    """Quantize to destination scale; reject NaN/Inf/overflow."""
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception as exc:
        raise ValueError(f'{table}.{column}: invalid decimal input {value!r}') from exc
    if not amount.is_finite():
        raise ValueError(f'{table}.{column}: non-finite decimal {amount!r}')
    with localcontext() as ctx:
        ctx.prec = max(spec.precision + 4, 60)
        quantized = amount.quantize(spec.quantizer, rounding=PERSISTENCE_DECIMAL_ROUNDING)
    if not sql_decimal_fits(quantized, spec):
        raise ValueError(
            f'{table}.{column}: decimal {amount!r} does not fit NUMERIC({spec.precision},{spec.scale})',
        )
    return quantized


def binding_diagnostics(
    *,
    table: str,
    column: str,
    raw_value,
    normalized: Decimal | None,
    spec: SqlDecimalColumn | None,
    sql_type: str | None,
) -> dict:
    raw_decimal = raw_value if isinstance(raw_value, Decimal) else None
    return {
        'table': table,
        'column': column,
        'python_type': type(raw_value).__name__,
        'sql_type': sql_type,
        'destination_precision': spec.precision if spec else None,
        'destination_scale': spec.scale if spec else None,
        'input_scale': decimal_scale(raw_decimal) if raw_decimal is not None else None,
        'input_digit_count': len(decimal_digit_tuple(raw_decimal)) if raw_decimal is not None else None,
        'normalized_scale': decimal_scale(normalized) if normalized is not None else None,
        'normalized': str(normalized) if normalized is not None else None,
    }


def sqlalchemy_numeric_type(spec: SqlDecimalColumn):
    from sqlalchemy import Numeric

    return Numeric(spec.precision, spec.scale, asdecimal=True)


def prepare_decimal_insert_payload(
    schema,
    table: str,
    payload: dict,
) -> tuple[dict, list[dict]]:
    """Normalize Decimal columns and collect development bind diagnostics."""
    fq_table = f'pt.{table}'
    prepared = dict(payload)
    diagnostics: list[dict] = []
    for key, value in list(prepared.items()):
        if not isinstance(value, Decimal):
            continue
        spec = schema.decimal_spec(table, key)
        if spec is None:
            continue
        meta = schema.column_meta(table, key)
        normalized = normalize_sql_decimal(
            value,
            spec,
            column=key,
            table=fq_table,
        )
        diagnostics.append(
            binding_diagnostics(
                table=fq_table,
                column=key,
                raw_value=value,
                normalized=normalized,
                spec=spec,
                sql_type=str(meta.get('type_name')) if meta else None,
            ),
        )
        prepared[key] = normalized
    return prepared, diagnostics


def typed_insert_statement(table_fq: str, payload: dict, schema, table_key: str):
    """Build INSERT text() with explicit Numeric bindparams for DECIMAL columns."""
    from sqlalchemy import bindparam, text

    names = tuple(payload)
    stmt = text(
        f'INSERT INTO {table_fq} ({",".join(names)}) '
        f'VALUES ({",".join(":" + name for name in names)})',
    )
    bind_params = []
    for name in names:
        spec = schema.decimal_spec(table_key, name)
        if spec is not None:
            bind_params.append(bindparam(name, type_=sqlalchemy_numeric_type(spec)))
    if bind_params:
        stmt = stmt.bindparams(*bind_params)
    return stmt