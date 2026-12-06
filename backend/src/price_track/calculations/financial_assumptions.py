"""Authoritative working-draft financial assumption checks (FIN-03 bench; no silent overrides)."""
from __future__ import annotations

from decimal import Decimal

from price_track.calculations.approved_core import BENCH_RATE, CALCULATION_REVISION_LABEL

BENCH_ASSUMPTION_BLOCKER = (
    'Snapshot bench assumption differs from the approved Step 6E 5% calculation (FIN-03)'
)


def bench_loading_fraction(value) -> Decimal | None:
    if value is None:
        return None
    try:
        fraction = Decimal(str(value))
    except Exception:
        return None
    if not fraction.is_finite():
        return None
    return fraction


def bench_assumption_blockers(bench_loading_pct) -> tuple[str, ...]:
    """Fail closed when persisted bench does not match the approved calculation engine rate."""
    fraction = bench_loading_fraction(bench_loading_pct)
    if fraction is None:
        return ('Incomplete snapshot financial assumptions; no Current Draft fallback used',)
    if fraction != BENCH_RATE:
        return (BENCH_ASSUMPTION_BLOCKER,)
    return ()


def draft_assumption_blockers(assumptions: dict) -> tuple[str, ...]:
    """Non-bench assumption gates for durable snapshots (currency + bench)."""
    blockers: list[str] = []
    if assumptions.get('currency_code') != 'USD':
        blockers.append('Snapshot reporting currency requires an approved FX source')
    blockers.extend(bench_assumption_blockers(assumptions.get('bench_loading_pct')))
    return tuple(dict.fromkeys(blockers))


def calculation_revision_metadata_warning(calculation_revision: str | None) -> str | None:
    """Informational only — does not select a different calculator implementation."""
    if not calculation_revision or calculation_revision == CALCULATION_REVISION_LABEL:
        return None
    return (
        f'Working draft calculation_revision {calculation_revision!r} is legacy metadata; '
        f'the engine in use is {CALCULATION_REVISION_LABEL!r} (approved_core / preview_inputs).'
    )