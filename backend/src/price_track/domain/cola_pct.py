"""COLA storage convention: pt.cola_rule.cola_pct is a unit fraction (0.03 = 3%)."""
from __future__ import annotations

from decimal import Decimal

DISPLAY_SCALE = Decimal('100')


def storage_to_display_percent(stored: Decimal | float | None) -> float | None:
    if stored is None:
        return None
    value = Decimal(str(stored))
    if value > Decimal('1'):
        return float(value)
    return float(value * DISPLAY_SCALE)


def display_percent_to_storage(display: Decimal | float) -> Decimal:
    value = Decimal(str(display))
    if value < 0 or value > DISPLAY_SCALE:
        raise ValueError('COLA % out of range')
    return value / DISPLAY_SCALE


def interpret_stored_cola_pct(
    stored: Decimal | float | None,
) -> tuple[float | None, float | None, bool, str | None]:
    """Return (display_percent, storage_raw, invalid, reason)."""
    if stored is None:
        return None, None, False, None
    value = Decimal(str(stored))
    raw = float(value)
    if value < 0:
        return None, raw, True, 'negative COLA storage value'
    if value <= Decimal('1'):
        return float(value * DISPLAY_SCALE), raw, False, None
    if value <= DISPLAY_SCALE:
        return None, raw, True, 'COLA stored as display percent; expected unit fraction (e.g. 0.03 for 3%)'
    return None, raw, True, 'COLA storage value out of range'