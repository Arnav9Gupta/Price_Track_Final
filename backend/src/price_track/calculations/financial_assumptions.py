"""Authoritative working-draft financial assumption checks (FIN-03 bench; no silent overrides)."""
from __future__ import annotations

import os
from decimal import Decimal

from price_track.calculations.approved_core import BENCH_RATE, CALCULATION_REVISION_LABEL

BENCH_ASSUMPTION_BLOCKER = (
    'Snapshot bench assumption differs from the approved Step 6E 5% calculation (FIN-03)'
)
INVALID_BENCH_RANGE_BLOCKER = 'bench_loading_pct must be between 0 and 1 inclusive'


def fin03_mandatory_bench_policy_enabled() -> bool:
    """Env FIN03_MANDATORY_BENCH_POLICY wins (tests); else Settings when loadable."""
    if os.environ.get('FIN03_MANDATORY_BENCH_POLICY', '').strip().lower() in ('1', 'true', 'yes'):
        return True
    try:
        from price_track.config import get_settings

        return get_settings().fin03_mandatory_bench_policy
    except Exception:
        return False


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


def bench_fraction_in_valid_range(fraction: Decimal) -> bool:
    return Decimal(0) <= fraction <= Decimal(1)


def effective_bench_rate(bench_loading_pct=None) -> Decimal:
    """Calculation rate: fixed 5% when FIN-03 mandatory policy is on; else persisted draft fraction."""
    if fin03_mandatory_bench_policy_enabled():
        return BENCH_RATE
    if bench_loading_pct is None:
        return BENCH_RATE
    fraction = bench_loading_fraction(bench_loading_pct)
    if fraction is None:
        raise ValueError(INVALID_BENCH_RANGE_BLOCKER)
    if not bench_fraction_in_valid_range(fraction):
        raise ValueError(INVALID_BENCH_RANGE_BLOCKER)
    return fraction


def bench_assumption_blockers(bench_loading_pct) -> tuple[str, ...]:
    """Fail closed on missing/invalid bench; exact 5% only when mandatory FIN-03 policy is enabled."""
    fraction = bench_loading_fraction(bench_loading_pct)
    if fraction is None:
        return ('Incomplete snapshot financial assumptions; no Current Draft fallback used',)
    if not bench_fraction_in_valid_range(fraction):
        return (INVALID_BENCH_RANGE_BLOCKER,)
    if fin03_mandatory_bench_policy_enabled() and fraction != BENCH_RATE:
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