"""Read-only financial preview; never represents incomplete costs as a quote."""
from decimal import Decimal, localcontext
from fastapi import HTTPException
from sqlalchemy import text
from price_track.services.resources import ResourceService
from price_track.calculations.workbook import EffortInputs, effort
from price_track.calculations.approved_core import (
    ApprovedResourceInput,
    BENCH_RATE,
    ONSHORE_GM_TARGET,
    OFFSHORE_GM_TARGET,
    calculate_resource,
)
from price_track.schemas.financial import FinancialPreview
from price_track.repositories.additional_costs import AdditionalCostRepository
from price_track.calculations.saved_additional_costs import aggregate_saved_costs
from price_track.calculations.workbook import contribution_margin


class FinancialService:
    def __init__(self, session, principal):
        self.session = session
        self.principal = principal
        self.resources = ResourceService(session, principal)

    def preview(self, case_id):
        from price_track.security.financial_guard import FinancialGuard

        guard = FinancialGuard(self.session, self.principal)
        # Read-only transaction; SQL Server snapshot consistency is not assumed.
        with self.session.begin():
            draft_id = self.resources.scope(case_id)
            hours = self.session.scalar(text(
                'SELECT hours_per_month FROM pt.working_draft WHERE draft_id=:id'
            ), {'id': str(draft_id)})
            rows = self.resources.repo.list(draft_id)
            committed = AdditionalCostRepository(self.session).rows_for_draft(draft_id)
            try:
                saved_total, saved_count = aggregate_saved_costs(committed)
            except ValueError:
                payload = preview_inputs(case_id, hours, rows, saved_cost_error=True)
                if not guard.can_view_costs():
                    redacted = guard.redact_financial_preview(payload.model_dump())
                    return FinancialPreview.model_validate(redacted)
                return payload
            payload = preview_inputs(
                case_id,
                hours,
                rows,
                saved_additional_cost=saved_total,
                saved_cost_items=saved_count,
            )
            if not guard.can_view_costs():
                redacted = guard.redact_financial_preview(payload.model_dump())
                return FinancialPreview.model_validate(redacted)
            return payload


def preview_inputs(case_id, hours, rows, *, saved_additional_cost=None,
                   saved_cost_items=None, saved_cost_error=False):
    """Regional values are provisional; overall totals require saved-cost evidence."""
    blockers = [
        'FIN-05: saved Additional Costs not verified for this preview' if saved_additional_cost is None else None,
        'FIN-06: fixed-overhead threshold source unavailable',
        'FIN-07: achieved/projected GM methodology unavailable',
        'FIN-12: rounding mode and non-USD FX source not established',
        'SQL read consistency: snapshot isolation not verified',
    ]
    blockers = [item for item in blockers if item is not None]
    if saved_cost_error:
        blockers.append('FIN-05: inconsistent committed Additional Costs metadata')
    if not rows:
        blockers.append('No resource estimates')
    lines = []
    regions = {side: {'committed_hours': Decimal(0), 'billable_hours': Decimal(0)}
               for side in ('Onshore', 'Offshore')}
    money = {side: {'resource_cost': Decimal(0), 'revenue': Decimal(0)}
             for side in ('Onshore', 'Offshore')}
    invalid = False
    with localcontext() as ctx:
        ctx.prec = 60
        for row in rows:
            side = row['delivery_side']
            if side not in regions:
                raise HTTPException(422, 'Unsupported delivery side in draft')
            inputs = EffortInputs(people=row['people'], months=row['months'],
                                  hours_per_month=hours, billability_pct=row['billability_pct'])
            calculated = effort(inputs)
            lines.append(dict(draft_resource_id=row['draft_resource_id'],
                              delivery_side=side, **calculated))
            for key in regions[side]:
                regions[side][key] += calculated[key]
            if row['effective_cost_rate'] is None or row['effective_price_rate'] is None:
                invalid = True
                blockers.append('Missing effective rates for resource ' + str(row['draft_resource_id']))
                continue
            if row.get('rate_currency') != 'USD':
                invalid = True
                blockers.append('Missing approved USD rate/FX for resource ' + str(row['draft_resource_id']))
                continue
            if type(row.get('unused_capacity_covered')) is not bool:
                invalid = True
                blockers.append('Missing unused-capacity coverage for resource ' + str(row['draft_resource_id']))
                continue
            try:
                result = calculate_resource(ApprovedResourceInput(
                    side=side, effort_inputs=inputs,
                    effective_cost_rate=row['effective_cost_rate'],
                    effective_price_rate=row['effective_price_rate'],
                    unused_capacity_covered=row['unused_capacity_covered'],
                    rate_currency=row['rate_currency'],
                ))
            except ValueError:
                invalid = True
                blockers.append('Invalid financial rate or coverage input for resource ' + str(row['draft_resource_id']))
                continue
            money[side]['resource_cost'] += result.resource_cost
            money[side]['revenue'] += result.revenue

    # The overall figures are PROVISIONAL only. Project quote totals stay blocked
    # until all non-cost dependencies (GM, floor, rounding, FX) are resolved.
    cost_available = not invalid and bool(rows) and not saved_cost_error and saved_additional_cost is not None
    if cost_available:
        from price_track.calculations.workbook import require_decimal
        require_decimal(saved_additional_cost)
        if saved_additional_cost < 0:
            raise HTTPException(422, 'Invalid saved Additional Costs')
        resource_cost = sum((r['resource_cost'] for r in money.values()), Decimal(0))
        bench = resource_cost * BENCH_RATE
        provisional_total_cost = resource_cost + bench + saved_additional_cost
        provisional_total_revenue = sum((r['revenue'] for r in money.values()), Decimal(0))
        provisional_cm = contribution_margin(provisional_total_cost, provisional_total_revenue)
    else:
        provisional_total_cost = provisional_total_revenue = provisional_cm = None
    # Do not expose misleading partial regional totals when any line is invalid.
    return FinancialPreview(
        case_id=case_id, lines=lines, regions=regions, blockers=blockers,
        warnings=['Provisional regional resource values only; overall quote remains blocked.',
                  'Bench is 5% of resource cost but cannot establish a complete project total.'],
        provisional_regions=None if invalid or not rows else money,
        provisional_bench_cost=None if invalid or not rows else
            sum((r['resource_cost'] for r in money.values()), Decimal(0)) * BENCH_RATE,
        saved_additional_cost=saved_additional_cost if cost_available else None,
        saved_cost_items=saved_cost_items if cost_available else None,
        provisional_total_cost=provisional_total_cost,
        provisional_total_revenue=provisional_total_revenue,
        provisional_overall_cm_pct=provisional_cm,
        projected_onshore_gm_pct=ONSHORE_GM_TARGET if cost_available else None,
        projected_offshore_gm_pct=OFFSHORE_GM_TARGET if cost_available else None,
    )
