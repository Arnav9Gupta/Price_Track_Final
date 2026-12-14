"""Recompute Actual GM on durable snapshots when vertical master context improves."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from price_track.services.draft_saved_calculation import preview_for_persisted_state


def enrich_snapshot_actual_gm(
    session,
    case_id: UUID,
    draft_id: UUID,
    state: dict,
    normalized: dict,
    *,
    opportunity_reader=None,
) -> tuple[dict, list[str]]:
    """Merge actual GM fields from the calculation engine when absent on stored JSON."""
    if normalized.get('actual_overall_gm_pct') is not None:
        return normalized, []

    preview = preview_for_persisted_state(
        session,
        case_id,
        draft_id,
        state,
        opportunity_reader=opportunity_reader,
    )
    if preview is None:
        return normalized, []

    extra_blockers = [b for b in preview.blockers if b.startswith('FIN-07')]
    if preview.actual_overall_gm_pct is None:
        return normalized, extra_blockers

    merged = dict(normalized)
    merged['actual_overall_gm_pct'] = preview.actual_overall_gm_pct
    merged['actual_onshore_gm_pct'] = preview.actual_onshore_gm_pct
    merged['actual_offshore_gm_pct'] = preview.actual_offshore_gm_pct
    merged['provisional_onshore_cm_pct'] = (
        preview.provisional_onshore_cm_pct
        if preview.provisional_onshore_cm_pct is not None
        else merged.get('provisional_onshore_cm_pct')
    )
    merged['provisional_offshore_cm_pct'] = (
        preview.provisional_offshore_cm_pct
        if preview.provisional_offshore_cm_pct is not None
        else merged.get('provisional_offshore_cm_pct')
    )
    if getattr(preview, 'project_vertical', None):
        merged['project_vertical'] = preview.project_vertical
    for ratio_key in ('gm_onshore_ratio', 'gm_offshore_ratio', 'gm_overall_ratio'):
        val = getattr(preview, ratio_key, None)
        if val is not None:
            merged[ratio_key] = val
    return merged, []