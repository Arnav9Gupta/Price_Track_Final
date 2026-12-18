"""Persist Step 6E provisional totals and capture-time context onto pt.scenario_result."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import text

from price_track.services.draft_financial_context import snapshot_context_for_persist
from price_track.services.financial import _draft_context
from price_track.services.scenarios import provisional


def finalize_scenario_financials(
    repo,
    session,
    *,
    case_id,
    draft_id,
    scenario_id,
    assumptions: dict,
    resources: list,
    costs: list,
    opportunity_reader=None,
) -> tuple[object | None, list[str]]:
    """Run approved preview_inputs path and write totals + GM/COLA snapshot columns when valid."""
    ctx = _draft_context(
        session,
        case_id,
        draft_id,
        opportunity_reader=opportunity_reader,
        stored_result=assumptions,
    )
    preview, blockers = provisional(
        case_id,
        assumptions,
        resources,
        costs,
        is_renewal=ctx['is_renewal'],
        cola_fraction=ctx['cola_fraction'],
        project_vertical=ctx['project_vertical'],
        gm_ratios=ctx['gm_ratios'],
    )
    if ctx.get('context_blockers') and preview is not None:
        preview.blockers.extend(ctx['context_blockers'])
    if hasattr(repo, 'upsert_financial_snapshot'):
        repo.upsert_financial_snapshot(scenario_id, snapshot_context_for_persist(ctx))
    if (
        preview is not None
        and preview.provisional_total_cost is not None
        and hasattr(repo, 'write_scenario_calculated_totals')
    ):
        gm = getattr(preview, 'actual_overall_gm_pct', None)
        repo.write_scenario_calculated_totals(
            scenario_id,
            total_cost=preview.provisional_total_cost,
            total_revenue=preview.provisional_total_revenue,
            cm_pct=preview.provisional_overall_cm_pct,
            projected_gm_pct=gm,
        )
    return preview, blockers


def _decimalish(value) -> Decimal | None:
    if value is None:
        return None
    try:
        d = Decimal(str(value))
        return d if d.is_finite() else None
    except Exception:
        return None