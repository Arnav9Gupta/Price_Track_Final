"""Authoritative financial snapshot selection for approval submit / submit-preview."""
from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text

from price_track.services.draft_saved_calculation import DraftSavedCalculationService
from price_track.services.financial_gm_enrichment import enrich_snapshot_actual_gm
from price_track.services.financial_snapshot import (
    _fin07_stale_blocker_message,
    approval_submission_snapshot_readiness,
    financial_snapshot_readiness,
    normalize_financial_snapshot_dict,
)

log = logging.getLogger('price_track.approval_snapshot')

_GM_AND_CONTEXT_FIELDS = (
    'actual_overall_gm_pct',
    'actual_onshore_gm_pct',
    'actual_offshore_gm_pct',
    'provisional_onshore_cm_pct',
    'provisional_offshore_cm_pct',
    'provisional_overall_cm_pct',
    'project_vertical',
    'project_vertical_source',
    'gm_onshore_ratio',
    'gm_offshore_ratio',
    'gm_overall_ratio',
    'projected_onshore_gm_pct',
    'projected_offshore_gm_pct',
)


def _load_provisional_preview_json(session, version_id: str | None) -> tuple[dict | None, str | None]:
    if not version_id:
        return None, None
    raw = session.scalar(
        text(
            'SELECT preview_json FROM pt.version_provisional_result WHERE version_id=:v',
        ),
        {'v': str(version_id)},
    )
    if not raw:
        return None, 'version_provisional_result_missing'
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None, 'version_provisional_result_invalid_json'
    return (parsed if isinstance(parsed, dict) else None), 'version_provisional_result'


def _merge_saved_gm_fields(base: dict, saved: dict) -> dict:
    merged = dict(base)
    for key in _GM_AND_CONTEXT_FIELDS:
        if saved.get(key) is not None and merged.get(key) is None:
            merged[key] = saved[key]
    return merged


def resolve_saved_calculation_snapshot(
    session,
    case_id: UUID,
    draft_id: UUID,
    state: dict,
    *,
    opportunity_reader=None,
) -> tuple[dict | None, str]:
    draft = state.get('draft') or {}
    saved_revision = draft.get('saved_revision')
    saved_at = draft.get('saved_at')
    if not saved_revision or not saved_at:
        return None, 'saved_revision_unavailable'
    resolved = DraftSavedCalculationService(session, opportunity_reader).resolve(
        case_id,
        UUID(str(draft_id)),
        saved_revision=saved_revision,
        saved_at=saved_at,
    )
    preview = resolved.get('financial_preview') if isinstance(resolved, dict) else None
    if not isinstance(preview, dict):
        return None, resolved.get('source') or 'saved_calculation_missing'
    normalized, _blockers = financial_snapshot_readiness(preview)
    if not normalized:
        return None, 'saved_calculation_not_ready'
    enriched, _ = enrich_snapshot_actual_gm(
        session,
        case_id,
        UUID(str(draft_id)),
        state,
        normalized,
        opportunity_reader=opportunity_reader,
    )
    source = str(resolved.get('source') or 'case_event')
    return enriched, f'saved_calculation:{source}'


def resolve_approval_financial_snapshot(
    session,
    case_id: UUID,
    draft_id: UUID,
    state: dict,
    version_row: dict | None,
    *,
    opportunity_reader=None,
) -> tuple[dict | None, str]:
    """
    Approval routing uses the durable Saved Calculation for the current saved_revision.

    Captured version_provisional_result supplies structural totals when aligned on revision,
    but must not override valid Actual GM from the saved calculation.
    """
    saved_norm, saved_source = resolve_saved_calculation_snapshot(
        session,
        case_id,
        draft_id,
        state,
        opportunity_reader=opportunity_reader,
    )

    version_id = str(version_row['version_id']) if version_row and version_row.get('version_id') else None
    captured_revision = version_row.get('captured_draft_revision') if version_row else None
    draft_revision = (state.get('draft') or {}).get('saved_revision')

    provisional_raw, provisional_label = _load_provisional_preview_json(session, version_id)
    provisional_norm, _ = financial_snapshot_readiness(
        provisional_raw if isinstance(provisional_raw, dict) else None,
    )

    if saved_norm and provisional_norm:
        same_revision = (
            captured_revision
            and draft_revision
            and str(captured_revision) == str(draft_revision)
        )
        if same_revision:
            merged = _merge_saved_gm_fields(provisional_norm, saved_norm)
            if saved_norm.get('actual_overall_gm_pct') is not None:
                merged['actual_overall_gm_pct'] = saved_norm['actual_overall_gm_pct']
            if saved_norm.get('actual_onshore_gm_pct') is not None:
                merged['actual_onshore_gm_pct'] = saved_norm['actual_onshore_gm_pct']
            if saved_norm.get('actual_offshore_gm_pct') is not None:
                merged['actual_offshore_gm_pct'] = saved_norm['actual_offshore_gm_pct']
            for key in ('project_vertical', 'project_vertical_source', 'gm_onshore_ratio', 'gm_offshore_ratio', 'gm_overall_ratio'):
                if saved_norm.get(key) is not None:
                    merged[key] = saved_norm[key]
            return _sanitize_approval_snapshot(merged), f'{provisional_label}+merged:{saved_source}'

        if provisional_norm.get('actual_overall_gm_pct') is not None:
            return provisional_norm, provisional_label or 'version_provisional_result'
        return saved_norm, saved_source

    if saved_norm:
        return _sanitize_approval_snapshot(saved_norm), saved_source

    if provisional_norm:
        enriched, _ = enrich_snapshot_actual_gm(
            session,
            case_id,
            UUID(str(draft_id)),
            state,
            provisional_norm,
            opportunity_reader=opportunity_reader,
        )
        return _sanitize_approval_snapshot(enriched), provisional_label or 'version_provisional_result'

    return None, 'financial_snapshot_unavailable'


def _sanitize_approval_snapshot(snapshot: dict) -> dict:
    """Drop stale calculation blockers; quote restrictions stay in quote_blockers only."""
    out = dict(snapshot)
    if out.get('actual_overall_gm_pct') is not None:
        blockers = out.get('blockers')
        if isinstance(blockers, list):
            out['blockers'] = [b for b in blockers if not _fin07_stale_blocker_message(str(b))]
    return out


def log_snapshot_transition(
    logger: logging.Logger,
    *,
    phase: str,
    case_id: UUID,
    draft_id: UUID | None = None,
    state: dict | None = None,
    version_row: dict | None = None,
    snapshot: dict | None = None,
    snapshot_source: str | None = None,
) -> None:
    import os

    if os.environ.get('APP_ENV', 'development') != 'development' and not os.environ.get('PT_DEBUG_TRACE'):
        return

    draft = (state or {}).get('draft') or {}
    normalized = normalize_financial_snapshot_dict(snapshot) if snapshot else None
    payload = {
        'phase': phase,
        'case_id': str(case_id),
        'draft_id': str(draft_id) if draft_id else None,
        'current_revision': None,
        'saved_revision': draft.get('saved_revision'),
        'captured_draft_revision': version_row.get('captured_draft_revision') if version_row else None,
        'version_id': str(version_row['version_id']) if version_row and version_row.get('version_id') else None,
        'version_status': version_row.get('version_status') if version_row else None,
        'financial_snapshot_source': snapshot_source,
        'project_vertical': (normalized or {}).get('project_vertical'),
        'gm_overall_ratio': (normalized or {}).get('gm_overall_ratio'),
        'overall_cm_pct': (normalized or {}).get('provisional_overall_cm_pct'),
        'actual_overall_gm_pct': (normalized or {}).get('actual_overall_gm_pct'),
        'financial_status': (snapshot or {}).get('status') if isinstance(snapshot, dict) else None,
        'blockers': (snapshot or {}).get('blockers') if isinstance(snapshot, dict) else None,
        'quote_blockers': (snapshot or {}).get('quote_blockers') if isinstance(snapshot, dict) else None,
    }
    if state:
        from price_track.services.scenarios import current_revision

        try:
            payload['current_revision'] = current_revision(state)
        except Exception:
            pass
    if normalized and payload['actual_overall_gm_pct'] is not None:
        payload['governance_routing_gm'] = normalized.get('actual_overall_gm_pct')
    logger.info('approval_snapshot_transition %s', payload)