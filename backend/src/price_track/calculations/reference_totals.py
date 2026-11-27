"""Pure Excel reference calculations, NOT Price Track pricing-policy selection.

Workbook: Revenue & Cost_Onshore / Revenue & Cost_Offshore (trailing
space in offshore sheet), row 9 L/M and row 29 L/M; Margin_Summary E6/E7.
No rounding, FX, bench, unused-capacity charging, or Additional Costs.
"""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import Literal

from price_track.calculations.workbook import (
    EffortInputs, effort, workbook_row_cost, workbook_target_revenue,
    contribution_margin, require_decimal,
)

Side = Literal['Onshore', 'Offshore']


@dataclass(frozen=True)
class WorkbookReferenceRow:
    side: Side
    inputs: EffortInputs
    cost_rate: Decimal
    target_cm: Decimal


@dataclass(frozen=True)
class WorkbookReferenceLine:
    side: Side
    committed_hours: Decimal
    billable_hours: Decimal
    cost: Decimal
    target_revenue: Decimal


@dataclass(frozen=True)
class WorkbookReferenceRegion:
    cost: Decimal
    target_revenue: Decimal
    cm_pct: Decimal | None


def reference_row(row: WorkbookReferenceRow) -> WorkbookReferenceLine:
    """Mirror workbook L9/M9 using explicit, caller-supplied reference inputs."""
    if row.side not in ('Onshore', 'Offshore'):
        raise ValueError('Unsupported delivery side')
    require_decimal(row.cost_rate, row.target_cm)
    with localcontext() as ctx:
        ctx.prec = 60
        hours = effort(row.inputs)
        cost = workbook_row_cost(hours['billable_hours'], row.cost_rate)
        revenue = workbook_target_revenue(cost, row.target_cm)
        return WorkbookReferenceLine(row.side, hours['committed_hours'],
                                     hours['billable_hours'], cost, revenue)


def reference_regions(rows: list[WorkbookReferenceRow]) -> dict[str, WorkbookReferenceRegion]:
    """Mirror SUM(L9:L28)/SUM(M9:M28), then regional CM (E6/E7).

    Explicit row inputs are required; no SQL lookup or default pricing mode.
    """
    with localcontext() as ctx:
        ctx.prec = 60
        totals = {side: [Decimal(0), Decimal(0)] for side in ('Onshore', 'Offshore')}
        for row in rows:
            line = reference_row(row)
            totals[line.side][0] += line.cost
            totals[line.side][1] += line.target_revenue
        return {
            side: WorkbookReferenceRegion(cost, revenue, contribution_margin(cost, revenue))
            for side, (cost, revenue) in totals.items()
        }

@dataclass(frozen=True)
class WorkbookReferenceProject:
    """Workbook-only regional sum; excludes bench, IP and Additional Costs."""
    regions: dict[str, WorkbookReferenceRegion]
    cost: Decimal
    target_revenue: Decimal
    cm_pct: Decimal | None


def reference_project(rows: list[WorkbookReferenceRow]) -> WorkbookReferenceProject:
    """Sum both regions without choosing Price Track pricing or rounding policy.

    Mirrors only regional cost/revenue contributions to Margin_Summary C6:C7,
    D6:D7. NOT workbook C10/D10 because bench/IP components are excluded.
    """
    regions = reference_regions(rows)
    with localcontext() as ctx:
        ctx.prec = 60
        cost = sum((r.cost for r in regions.values()), Decimal(0))
        revenue = sum((r.target_revenue for r in regions.values()), Decimal(0))
        return WorkbookReferenceProject(regions, cost, revenue,
                                        contribution_margin(cost, revenue))


def reference_price_revenue(billable_hours: Decimal, price_rate: Decimal) -> Decimal:
    """Independent price-times-hours comparator, NOT approved revenue precedence."""
    require_decimal(billable_hours, price_rate)
    if billable_hours < 0 or price_rate < 0:
        raise ValueError('Negative inputs')
    with localcontext() as ctx:
        ctx.prec = 60
        return billable_hours * price_rate


def compare_reference_revenue(
    billable_hours: Decimal, cost_rate: Decimal,
    price_rate: Decimal, target_cm: Decimal,
) -> dict[str, Decimal]:
    """Expose both candidate revenues, never select either for a live quote."""
    cost = workbook_row_cost(billable_hours, cost_rate)
    return {
        'workbook_target_revenue': workbook_target_revenue(cost, target_cm),
        'price_based_revenue': reference_price_revenue(billable_hours, price_rate),
    }
