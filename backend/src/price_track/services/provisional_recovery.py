"""Read-only eligibility for recovering blocked Provisional V1 after assumption correction (no SQL writes)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text

from price_track.services.financial_snapshot import financial_snapshot_readiness


def assess_provisional_recovery(
    session,
    *,
    case_id: UUID,
    draft_id: UUID,
    current_saved_revision: str | None,
) -> dict:
    """
    Describe whether a new capture can proceed without mutating blocked version rows.

    Immutable version_provisional_result rows cannot be updated (pt.TR_version_provisional_result_guard).
    Recovery is: align FIN-03 assumptions → Save Draft (new saved_revision) → submit capture for that revision.
  """
    row = session.execute(
        text(
            '''SELECT TOP (1) pv.version_id, pv.version_number, pv.version_status,
                      pv.captured_draft_revision, vpr.preview_json, vpr.financial_status
               FROM pt.pricing_version AS pv
               LEFT JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id
               WHERE pv.case_id=:c AND pv.source_draft_id=:d
               ORDER BY pv.version_number DESC''',
        ),
        {'c': str(case_id), 'd': str(draft_id)},
    ).mappings().first()
    pending = session.scalar(
        text(
            '''SELECT TOP (1) 1 FROM pt.approval_request AS ar
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
               WHERE pv.case_id=:c AND ar.request_status IN (N'Pending', N'InReview')''',
        ),
        {'c': str(case_id)},
    )
    out: dict = {
        'has_provisional_version': row is not None,
        'pending_approval_request': bool(pending),
        'recovery_path': [],
        'orphan_incomplete_provisional': False,
    }
    if not row:
        out['recovery_path'].append(
            'No captured version: fix working-draft FIN-03 assumptions, Save Draft, then submit.',
        )
        return out
    parsed = None
    if row.get('preview_json'):
        try:
            parsed = json.loads(row['preview_json'])
        except ValueError:
            parsed = None
    normalized, blockers = financial_snapshot_readiness(parsed)
    out['version_id'] = str(row['version_id'])
    out['version_number'] = row['version_number']
    out['version_status'] = row['version_status']
    out['captured_draft_revision'] = row['captured_draft_revision']
    out['saved_revision'] = current_saved_revision
    out['revision_matches_capture'] = (
        current_saved_revision is not None
        and str(row['captured_draft_revision']) == str(current_saved_revision)
    )
    out['orphan_incomplete_provisional'] = normalized is None and bool(blockers)
    if out['revision_matches_capture'] and out['orphan_incomplete_provisional']:
        out['recovery_path'].append(
            'Align bench_loading_pct to 0.05 (FIN-03) via reviewed data correction, then explicit Save Draft '
            'to advance saved_revision (content digest changes). Confirmed submit captures a new provisional '
            'row for the new revision; the blocked Provisional row remains historical evidence for the prior revision.',
        )
    elif not out['revision_matches_capture']:
        out['recovery_path'].append(
            'Saved revision differs from captured provisional revision: submit will capture for current saved revision '
            'after Save Draft when assumptions are FIN-03 aligned.',
        )
    if pending:
        out['recovery_path'].append('Resolve or complete pending approval requests before a new submission.')
    return out