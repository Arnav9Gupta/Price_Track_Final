"""Step 6E-D6: confirmed core pricing math; no SQL, FX or quote publication.

The caller must provide committed/saved Additional Costs. This module cannot
verify persistence or save-state and must not be used as a live quote endpoint.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Literal

from price_track.calculations.workbook import EffortInputs, effort, require_decimal, contribution_margin

BENCH_RATE = Decimal('0.05')  # FIN-03 confirmed Step 6E bench loading (fixed policy rate)
# Label stored on new working drafts / captured versions; legacy PROVISIONAL-UNVERIFIED-* rows are metadata only.
CALCULATION_REVISION_LABEL = 'STEP6E-APPROVED-CORE-FIN03'
ONSHORE_GM_TARGET = Decimal('0.35')
OFFSHORE_GM_TARGET = Decimal('0.40')
ANNUAL_HOURS = Decimal('1920')  # 160 hours/month × 12 months


@dataclass(frozen=True)
class ApprovedResourceInput:
    side: Literal['Onshore', 'Offshore']
    effort_inputs: EffortInputs
    effective_cost_rate: Decimal
    effective_price_rate: Decimal
    unused_capacity_covered: bool
    rate_currency: str = 'USD'


@dataclass(frozen=True)
class ApprovedResourceResult:
    side: str
    committed_hours: Decimal
    billable_hours: Decimal
    resource_cost: Decimal
    revenue: Decimal
    cm_pct: Decimal | None
    chargeable_unused_cost: Decimal


@dataclass(frozen=True)
class ApprovedProjectResult:
    regions: dict[str, dict[str, Decimal | None]]
    resource_cost: Decimal
    bench_base_cost: Decimal
    chargeable_unused_cost: Decimal
    bench_cost: Decimal
    saved_additional_cost: Decimal
    total_cost: Decimal
    total_revenue: Decimal
    overall_cm_pct: Decimal | None
    gm_targets: dict[str, Decimal]


def chargeable_unused_cost(
    committed_hours: Decimal,
    billability_pct: Decimal,
    effective_cost_rate: Decimal,
    *,
    covered: bool,
) -> Decimal:
    """Project-level chargeable unused capacity (excluded from resource line cost)."""
    if not covered:
        return Decimal(0)
    require_decimal(committed_hours, billability_pct, effective_cost_rate)
    unused_fraction = Decimal(1) - billability_pct
    if unused_fraction <= 0:
        return Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 60
        return committed_hours * unused_fraction * effective_cost_rate


def calculate_resource(row: ApprovedResourceInput) -> ApprovedResourceResult:
    if row.side not in ('Onshore', 'Offshore'):
        raise ValueError('Unsupported delivery side')
    if type(row.unused_capacity_covered) is not bool:
        raise ValueError('unused_capacity_covered must be bool')
    if row.rate_currency != 'USD':
        raise ValueError('Approved FX source required for non-USD rates')
    require_decimal(row.effective_cost_rate, row.effective_price_rate)
    if min(row.effective_cost_rate, row.effective_price_rate) < 0:
        raise ValueError('Negative effective rate')
    with localcontext() as ctx:
        ctx.prec = 60
        h = effort(row.effort_inputs)
        cost = h['billable_hours'] * row.effective_cost_rate
        revenue = h['billable_hours'] * row.effective_price_rate
        chargeable = chargeable_unused_cost(
            h['committed_hours'],
            row.effort_inputs.billability_pct,
            row.effective_cost_rate,
            covered=row.unused_capacity_covered,
        )
        return ApprovedResourceResult(
            row.side,
            h['committed_hours'],
            h['billable_hours'],
            cost,
            revenue,
            contribution_margin(cost, revenue),
            chargeable,
        )


def calculate_project(
    rows: list[ApprovedResourceInput],
    *,
    saved_additional_cost: Decimal,
    bench_loading_pct: Decimal | None = None,
) -> ApprovedProjectResult:
    """Caller must establish that additional cost is SAVED; never pass unsaved UI edits."""
    require_decimal(saved_additional_cost)
    if saved_additional_cost < 0:
        raise ValueError('Negative saved additional cost')
    if not rows:
        raise ValueError('No resources: financial totals unavailable')
    with localcontext() as ctx:
        ctx.prec = 60
        regions = {side: {'resource_cost': Decimal(0), 'revenue': Decimal(0), 'cm_pct': None}
                   for side in ('Onshore', 'Offshore')}
        chargeable_total = Decimal(0)
        for row in rows:
            result = calculate_resource(row)
            regions[result.side]['resource_cost'] += result.resource_cost
            regions[result.side]['revenue'] += result.revenue
            chargeable_total += result.chargeable_unused_cost
        for data in regions.values():
            data['cm_pct'] = contribution_margin(data['resource_cost'], data['revenue'])
        resource_cost = sum((d['resource_cost'] for d in regions.values()), Decimal(0))
        revenue = sum((d['revenue'] for d in regions.values()), Decimal(0))
        from price_track.calculations.financial_assumptions import effective_bench_rate

        bench_rate = effective_bench_rate(bench_loading_pct)
        bench_base = resource_cost * bench_rate
        bench_total = bench_base + chargeable_total
        total_cost = resource_cost + bench_total + saved_additional_cost
        return ApprovedProjectResult(
            regions,
            resource_cost,
            bench_base,
            chargeable_total,
            bench_total,
            saved_additional_cost,
            total_cost,
            revenue,
            contribution_margin(total_cost, revenue),
            {'Onshore': ONSHORE_GM_TARGET, 'Offshore': OFFSHORE_GM_TARGET},
        )


def display_usd(amount: Decimal, *, rounding: str) -> Decimal:
    """Display-only quantization; caller explicitly chooses approved rounding mode."""
    require_decimal(amount)
    if rounding not in ('ROUND_HALF_UP', 'ROUND_HALF_EVEN'):
        raise ValueError('Rounding mode not approved')
    from decimal import ROUND_HALF_EVEN
    return amount.quantize(Decimal('0.01'), rounding={
        'ROUND_HALF_UP': ROUND_HALF_UP, 'ROUND_HALF_EVEN': ROUND_HALF_EVEN,
    }[rounding])