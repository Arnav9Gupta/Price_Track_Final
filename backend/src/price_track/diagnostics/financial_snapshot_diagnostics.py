"""Read-only Saved Calculation / financial snapshot diagnostic stages."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text

from price_track.diagnostics.submit_preview_local import StageResult, _run_stage
from price_track.services.draft_saved_calculation import DRAFT_REVISION_SAVED, DraftSavedCalculationService
from price_track.services.financial_snapshot import financial_snapshot_readiness, missing_financial_fields


def run_financial_snapshot_stages(
    *,
    case_id: UUID,
    draft_id: UUID,
    saved_revision: str | None,
    saved_at,
    session,
    opportunity_reader,
) -> list[StageResult]:
    results: list[StageResult] = []

    def record(stage: StageResult) -> None:
        results.append(stage)

    if not saved_revision or not saved_at:
        record(
            StageResult(
                'saved_calculation_metadata',
                False,
                'working_draft missing saved_revision or saved_at',
                None,
            ),
        )
        record(
            StageResult(
                'financial_snapshot_resolution',
                True,
                'SKIPPED: no save metadata',
                {'skipped': True},
            ),
        )
        return results

    record(StageResult('saved_calculation_metadata', True, 'ok', {'saved_revision': saved_revision}))

    stage, resolved = _run_stage(
        'saved_calculation_resolve',
        lambda: DraftSavedCalculationService(session, opportunity_reader).resolve(
            case_id,
            draft_id,
            saved_revision=saved_revision,
            saved_at=saved_at,
        ),
        sql_hint='case_event -> version_provisional -> base_scenario -> persisted_draft_graph',
    )
    record(stage)
    if not stage.ok or not isinstance(resolved, dict):
        record(
            StageResult(
                'financial_snapshot_resolution',
                False,
                'resolve() did not return a payload',
                None,
            ),
        )
        return results

    record(
        StageResult(
            'saved_calculation_source',
            True,
            f"source={resolved.get('source')!r} available={resolved.get('available')}",
            {'source': resolved.get('source'), 'available': resolved.get('available')},
        ),
    )

    preview = resolved.get('financial_preview')
    stage_evt, _row = _run_stage(
        'draft_revision_saved_event_presence',
        lambda: session.execute(
            text(
                '''
                SELECT TOP (1) event_type, occurred_at
                FROM pt.case_event
                WHERE case_id = :cid AND event_type = :etype
                  AND JSON_VALUE(
                      CASE WHEN ISJSON(details_json) = 1 THEN details_json ELSE N'{}' END,
                      '$.saved_revision'
                  ) = :rev
                ORDER BY occurred_at DESC
                ''',
            ),
            {
                'cid': str(case_id),
                'etype': DRAFT_REVISION_SAVED,
                'rev': saved_revision,
            },
        ).mappings().first(),
        sql_hint='SELECT DraftRevisionSaved for saved_revision',
    )
    record(
        StageResult(
            stage_evt.name,
            stage_evt.ok,
            'ok' if _row else 'No DraftRevisionSaved row for saved revision',
            {'event_found': bool(_row)},
        ),
    )

    has_preview = isinstance(preview, dict) and bool(preview)
    record(
        StageResult(
            'financial_payload_presence',
            has_preview,
            'ok' if has_preview else 'financial_preview missing in resolved Saved Calculation',
            None,
        ),
    )
    if not has_preview:
        record(
            StageResult(
                'financial_snapshot_resolution',
                False,
                'Financial snapshot unavailable',
                {'reason': 'no financial_preview dict'},
            ),
        )
        return results

    normalized, blockers = financial_snapshot_readiness(preview)
    missing = missing_financial_fields(normalized)
    record(
        StageResult(
            'financial_field_completeness',
            not missing,
            'ok' if not missing else f'missing_fields={missing!r}',
            {'missing_fields': missing, 'blockers': blockers},
        ),
    )
    record(
        StageResult(
            'financial_snapshot_resolution',
            normalized is not None and not blockers,
            'ready' if normalized and not blockers else (blockers[0] if blockers else 'unavailable'),
            {'normalized': normalized is not None},
        ),
    )
    return results