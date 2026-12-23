"""Read-only financial preview; never represents incomplete costs as a quote."""
import logging
from decimal import Decimal, localcontext
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from price_track.config import get_settings
from price_track.diagnostics.approval_sql import development_503_detail, log_sqlalchemy_failure, workspace_sql_phase
from price_track.services.resources import ResourceService
from price_track.calculations.workbook import EffortInputs, effort
from price_track.calculations.approved_core import (
    ApprovedResourceInput,
    ONSHORE_GM_TARGET,
    OFFSHORE_GM_TARGET,
    calculate_resource,
)
from price_track.calculations.financial_assumptions import effective_bench_rate
from price_track.db.transactions import price_transaction
from price_track.schemas.financial import FinancialPreview
from price_track.repositories.additional_costs import AdditionalCostRepository
from price_track.calculations.saved_additional_costs import aggregate_saved_costs
from price_track.calculations.workbook import contribution_margin

_log = logging.getLogger('price_track.financial')


def _financial_sql_503(
    exc: SQLAlchemyError,
    *,
    operation: str,
    case_id,
    session,
    request_id=None,
) -> None:
    log_sqlalchemy_failure(
        _log,
        operation=operation,
        case_id=case_id,
        session=session,
        exc=exc,
        request_id=request_id,
    )
    if get_settings().app_env == 'development':
        raise HTTPException(
            status_code=503,
            detail=development_503_detail(
                exc,
                operation=operation,
                request_id=request_id,
                case_id=case_id,
                session=session,
                user_message='Financial data unavailable',
            ),
        ) from exc
    raise HTTPException(status_code=503, detail='Financial data unavailable') from exc


class FinancialService:
    def __init__(self, session, principal, *, opportunity_reader=None):
        self.session = session
        self.principal = principal
        self.opportunity_reader = opportunity_reader
        self.resources = ResourceService(session, principal)

    def preview(self, case_id, *, request_id=None):
        from price_track.security.financial_guard import FinancialGuard

        guard = FinancialGuard(self.session, self.principal)
        try:
            with price_transaction(self.session):
                with workspace_sql_phase(_log, 'financial_summary_scope', case_id, self.session):
                    draft_id = self.resources.scope(case_id)
                with workspace_sql_phase(_log, 'financial_summary_load', case_id, self.session):
                    draft_row = self.session.execute(
                        text(
                            'SELECT hours_per_month, bench_loading_pct '
                            'FROM pt.working_draft WHERE draft_id=:id'
                        ),
                        {'id': str(draft_id)},
                    ).mappings().first()
                    hours = draft_row['hours_per_month'] if draft_row else None
                    bench_loading_pct = (
                        draft_row['bench_loading_pct'] if draft_row else None
                    )
                    rows = self.resources.repo.list(draft_id)
                    committed = AdditionalCostRepository(self.session).rows_for_draft(draft_id)
                try:
                    saved_total, saved_count = aggregate_saved_costs(committed)
                except ValueError:
                    payload = self._preview_from_rows(
                        case_id,
                        draft_id,
                        hours,
                        rows,
                        bench_loading_pct=bench_loading_pct,
                        saved_cost_error=True,
                    )
                    if not guard.can_view_costs():
                        redacted = guard.redact_financial_preview(payload.model_dump())
                        return FinancialPreview.model_validate(redacted)
                    return payload
                payload = self._preview_from_rows(
                    case_id,
                    draft_id,
                    hours,
                    rows,
                    bench_loading_pct=bench_loading_pct,
                    saved_additional_cost=saved_total,
                    saved_cost_items=saved_count,
                )
                if not guard.can_view_costs():
                    redacted = guard.redact_financial_preview(payload.model_dump())
                    return FinancialPreview.model_validate(redacted)
                return payload
        except SQLAlchemyError as exc:
            _financial_sql_503(
                exc,
                operation='financial_summary',
                case_id=case_id,
                session=self.session,
                request_id=request_id,
            )

    def calculate_staged(self, case_id, *, hours_per_month, resource_lines, request_id=None, bench_loading_pct=None):
        """Non-persisting preview for staged resource inputs; committed Additional Costs only."""
        from price_track.security.financial_guard import FinancialGuard

        guard = FinancialGuard(self.session, self.principal)
        try:
            with price_transaction(self.session):
                with workspace_sql_phase(_log, 'financial_calculate_scope', case_id, self.session):
                    draft_id = self.resources.scope(case_id)
                with workspace_sql_phase(_log, 'financial_calculate_load', case_id, self.session):
                    staged_bench = bench_loading_pct
                    if hours_per_month is None or staged_bench is None:
                        draft_row = self.session.execute(
                            text(
                                'SELECT hours_per_month, bench_loading_pct '
                                'FROM pt.working_draft WHERE draft_id=:id'
                            ),
                            {'id': str(draft_id)},
                        ).mappings().first()
                        if draft_row:
                            if hours_per_month is None:
                                hours_per_month = draft_row['hours_per_month']
                            if staged_bench is None:
                                staged_bench = draft_row['bench_loading_pct']
                    bench_loading_pct = staged_bench
                    from price_track.calculations.master_rate_resolution import (
                        enrich_resource_rows_with_pricing_master,
                    )

                    rows = enrich_resource_rows_with_pricing_master(
                        self.session,
                        [dict(line) for line in resource_lines],
                        refresh_cost_from_master=True,
                    )
                    committed = AdditionalCostRepository(self.session).rows_for_draft(draft_id)
                try:
                    saved_total, saved_count = aggregate_saved_costs(committed)
                except ValueError:
                    payload = self._preview_from_rows(
                        case_id,
                        draft_id,
                        hours_per_month,
                        rows,
                        bench_loading_pct=bench_loading_pct,
                        saved_cost_error=True,
                    )
                else:
                    payload = self._preview_from_rows(
                        case_id,
                        draft_id,
                        hours_per_month,
                        rows,
                        bench_loading_pct=bench_loading_pct,
                        saved_additional_cost=saved_total,
                        saved_cost_items=saved_count,
                    )
                if not guard.can_view_costs():
                    redacted = guard.redact_financial_preview(payload.model_dump())
                    return FinancialPreview.model_validate(redacted)
                return payload
        except SQLAlchemyError as exc:
            _financial_sql_503(
                exc,
                operation='financial_calculate',
                case_id=case_id,
                session=self.session,
                request_id=request_id,
            )

    def _preview_from_rows(
        self,
        case_id,
        draft_id,
        hours,
        rows,
        *,
        bench_loading_pct=None,
        saved_additional_cost=None,
        saved_cost_items=None,
        saved_cost_error=False,
    ):
        with workspace_sql_phase(_log, 'draft_financial_context', case_id, self.session):
            ctx = _draft_context(
                self.session,
                case_id,
                draft_id,
                opportunity_reader=self.opportunity_reader,
            )
        payload = preview_inputs(
            case_id,
            hours,
            rows,
            bench_loading_pct=bench_loading_pct,
            saved_additional_cost=saved_additional_cost,
            saved_cost_items=saved_cost_items,
            saved_cost_error=saved_cost_error,
            is_renewal=ctx['is_renewal'],
            cola_fraction=ctx['cola_fraction'],
            discount_fraction=ctx['discount_fraction'],
            project_vertical=ctx['project_vertical'],
            gm_ratios=ctx['gm_ratios'],
        )
        if ctx.get('context_blockers'):
            payload.blockers.extend(ctx['context_blockers'])
        if ctx.get('context_warnings'):
            payload.warnings.extend(ctx['context_warnings'])
        return payload


def preview_inputs(
    case_id,
    hours,
    rows,
    *,
    bench_loading_pct=None,
    saved_additional_cost=None,
    saved_cost_items=None,
    saved_cost_error=False,
    is_renewal: bool = False,
    cola_fraction=None,
    discount_fraction=None,
    project_vertical: str | None = None,
    gm_ratios: dict | None = None,
):
    """Regional values are provisional; overall totals require saved-cost evidence."""
    from decimal import Decimal

    if saved_additional_cost is None and not saved_cost_error and rows:
        saved_additional_cost = Decimal(0)
        saved_cost_items = saved_cost_items if saved_cost_items is not None else 0

    blockers: list[str] = []
    if saved_additional_cost is None:
        blockers.append('FIN-05: saved Additional Costs not verified for this preview')
    if saved_cost_error:
        blockers.append('FIN-05: inconsistent committed Additional Costs metadata')

    quote_blockers: list[str] = [
        'FIN-12: non-USD FX and display rounding policy not established for official quote',
        'SQL read consistency: snapshot isolation not verified for official quote',
    ]
    warnings = [
        'FIN-12: calculations use full decimal precision; UI may round for display',
    ]
    if not rows:
        blockers.append('No resource estimates')
    lines = []
    regions = {side: {'committed_hours': Decimal(0), 'billable_hours': Decimal(0)}
               for side in ('Onshore', 'Offshore')}
    money = {side: {'resource_cost': Decimal(0), 'revenue': Decimal(0)}
             for side in ('Onshore', 'Offshore')}
    invalid = False
    chargeable_unused_total = Decimal(0)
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
            covered = row.get('unused_capacity_covered')
            bill = row.get('billability_pct')
            if type(covered) is not bool:
                if bill is not None and bill >= 1:
                    covered = True
                else:
                    invalid = True
                    blockers.append(
                        'Missing unused-capacity coverage for resource ' + str(row['draft_resource_id']))
                    continue
            try:
                result = calculate_resource(ApprovedResourceInput(
                    side=side, effort_inputs=inputs,
                    effective_cost_rate=row['effective_cost_rate'],
                    effective_price_rate=row['effective_price_rate'],
                    unused_capacity_covered=covered,
                    rate_currency=row['rate_currency'],
                ))
            except ValueError:
                invalid = True
                blockers.append('Invalid financial rate or coverage input for resource ' + str(row['draft_resource_id']))
                continue
            money[side]['resource_cost'] += result.resource_cost
            money[side]['revenue'] += result.revenue
            chargeable_unused_total += result.chargeable_unused_cost

    from price_track.calculations.financial_contract import (
        actual_gm_pct,
        apply_cola_and_discount,
        regional_cm,
    )

    cost_available = not invalid and bool(rows) and not saved_cost_error and saved_additional_cost is not None
    provisional_total_cost = provisional_total_revenue = provisional_cm = None
    provisional_base_revenue = provisional_net_revenue = None
    cola_applied = discount_applied = None
    bench = bench_base = None
    if cost_available:
        from price_track.calculations.workbook import require_decimal

        require_decimal(saved_additional_cost)
        if saved_additional_cost < 0:
            raise HTTPException(422, 'Invalid saved Additional Costs')
        resource_cost = sum((r['resource_cost'] for r in money.values()), Decimal(0))
        try:
            bench_rate = effective_bench_rate(bench_loading_pct)
        except ValueError as exc:
            invalid = True
            blockers.append(str(exc))
            bench_rate = None
        if bench_rate is not None:
            bench_base = resource_cost * bench_rate
            bench = bench_base + chargeable_unused_total
            provisional_total_cost = resource_cost + bench + saved_additional_cost
            provisional_base_revenue = sum((r['revenue'] for r in money.values()), Decimal(0))
            effective_cola = cola_fraction if is_renewal and cola_fraction is not None else None
            effective_discount = discount_fraction if discount_fraction is not None else Decimal(0)
            provisional_net_revenue, _cola_warn = apply_cola_and_discount(
                provisional_base_revenue,
                cola_fraction=effective_cola,
                discount_fraction=effective_discount,
            )
            warnings.extend(_cola_warn)
            cola_applied = effective_cola
            discount_applied = effective_discount
            provisional_total_revenue = provisional_net_revenue
            provisional_cm = contribution_margin(provisional_total_cost, provisional_net_revenue)
            from price_track.calculations.low_contribution_margin import (
                overall_cm_below_warning_threshold,
                format_notification_warning_context,
            )

            if overall_cm_below_warning_threshold(provisional_cm):
                warnings.append(format_notification_warning_context())
        else:
            bench_base = bench = None
            cost_available = False
    else:
        provisional_total_cost = provisional_total_revenue = provisional_cm = None
    # Do not expose misleading partial regional totals when any line is invalid.
    provisional_regions = None if invalid or not rows else money
    onshore_cm = (
        regional_cm(money['Onshore']['resource_cost'], money['Onshore']['revenue'])
        if provisional_regions
        else None
    )
    offshore_cm = (
        regional_cm(money['Offshore']['resource_cost'], money['Offshore']['revenue'])
        if provisional_regions
        else None
    )

    ratios = gm_ratios or {}
    actual_on = actual_gm_pct(onshore_cm, ratios.get('onshore'))
    actual_off = actual_gm_pct(offshore_cm, ratios.get('offshore'))
    actual_all = actual_gm_pct(provisional_cm, ratios.get('overall'))

    fin07_quote = (
        f'FIN-07: no Vertical GM Master row for project vertical {project_vertical!r}'
        if project_vertical and not gm_ratios
        else None
    )
    if fin07_quote:
        quote_blockers.append(
            'FIN-07: actual GM requires configured Vertical GM Master ratios for official quote',
        )
        if fin07_quote not in blockers:
            blockers.append(fin07_quote)
    elif project_vertical and gm_ratios and cost_available and actual_all is None:
        quote_blockers.append(
            'FIN-07: actual GM requires configured Vertical GM Master ratios for official quote',
        )
        warnings.append(
            'FIN-07: actual GM unavailable when Vertical GM Master ratio is missing',
        )

    gm_on = gm_off = gm_all = None
    if gm_ratios:
        gm_on = gm_ratios.get('onshore')
        gm_off = gm_ratios.get('offshore')
        gm_all = gm_ratios.get('overall')

    from price_track.policies.scenario_resource_rates import humanize_preview_blockers

    blockers = humanize_preview_blockers(blockers, rows)

    return FinancialPreview(
        case_id=case_id, lines=lines, regions=regions, blockers=blockers,
        warnings=warnings,
        quote_blockers=quote_blockers,
        provisional_regions=provisional_regions,
        provisional_onshore_cm_pct=onshore_cm,
        provisional_offshore_cm_pct=offshore_cm,
        provisional_bench_cost=bench if cost_available else None,
        provisional_bench_base_cost=bench_base if cost_available else None,
        provisional_chargeable_unused_cost=chargeable_unused_total if cost_available else None,
        saved_additional_cost=saved_additional_cost if cost_available else None,
        saved_cost_items=saved_cost_items if cost_available else None,
        provisional_total_cost=provisional_total_cost,
        provisional_total_revenue=provisional_total_revenue,
        provisional_base_revenue=provisional_base_revenue,
        provisional_net_revenue=provisional_net_revenue,
        cola_fraction_applied=cola_applied,
        discount_fraction_applied=discount_applied,
        provisional_overall_cm_pct=provisional_cm,
        projected_onshore_gm_pct=ONSHORE_GM_TARGET if cost_available else None,
        projected_offshore_gm_pct=OFFSHORE_GM_TARGET if cost_available else None,
        actual_onshore_gm_pct=actual_on if cost_available else None,
        actual_offshore_gm_pct=actual_off if cost_available else None,
        actual_overall_gm_pct=actual_all if cost_available else None,
        project_vertical=project_vertical,
        gm_onshore_ratio=gm_on,
        gm_offshore_ratio=gm_off,
        gm_overall_ratio=gm_all,
    )


def _empty_draft_context():
    from price_track.services.draft_financial_context import _empty_draft_context as empty

    return empty()


def _draft_context(session, case_id, draft_id, *, opportunity_reader=None, stored_result=None):
    """Discount, vertical and renewal COLA context for authoritative preview."""
    from price_track.services.draft_financial_context import (
        resolve_draft_financial_context,
        resolve_scenario_financial_context,
    )

    if not hasattr(session, 'execute'):
        return _empty_draft_context()
    if stored_result is not None:
        return resolve_scenario_financial_context(
            session,
            case_id,
            draft_id,
            stored_result,
            opportunity_reader=opportunity_reader,
        )
    return resolve_draft_financial_context(
        session,
        case_id,
        draft_id,
        opportunity_reader=opportunity_reader,
    )
