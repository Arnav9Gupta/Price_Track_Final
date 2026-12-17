"""Resolve the logical editable working version vs latest captured pricing version."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text


def latest_captured_version(session, case_id: UUID) -> tuple[int | None, str | None]:
    row = session.execute(
        text(
            '''
            SELECT TOP (1) version_number, version_status
            FROM pt.pricing_version
            WHERE case_id = :c
            ORDER BY version_number DESC
            ''',
        ),
        {'c': str(case_id)},
    ).mappings().first()
    if row is None:
        return None, None
    num = row.get('version_number')
    status = row.get('version_status')
    return (int(num) if num is not None else None), (str(status) if status is not None else None)


def logical_working_version_from_events(session, case_id: UUID) -> int | None:
    if not session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
        return None
    row = session.execute(
        text(
            '''
            SELECT TOP (1)
                CAST(
                    JSON_VALUE(
                        CASE WHEN ISJSON(details_json) = 1 THEN details_json ELSE N'{}' END,
                        '$.logical_version_number'
                    ) AS int
                ) AS logical_version_number
            FROM pt.case_event
            WHERE case_id = :c AND event_type = N'RevisedDraftCreated'
            ORDER BY occurred_at DESC, event_id DESC
            ''',
        ),
        {'c': str(case_id)},
    ).mappings().first()
    if row is None:
        return None
    logical = row.get('logical_version_number')
    return int(logical) if logical is not None else None


def resolve_active_working_version_number(
    session,
    case_id: UUID,
    *,
    draft_status: str | None,
) -> int | None:
    """Authoritative UI working version when the draft is editable for rework/resubmit."""
    status = (draft_status or '').strip()
    if status != 'Editable':
        return None
    captured_n, captured_status = latest_captured_version(session, case_id)
    from_event = logical_working_version_from_events(session, case_id)
    if from_event is not None:
        return from_event
    if captured_n is None:
        return None
    cap = (captured_status or '').strip()
    if cap in {'Returned', 'Approved', 'Submitted'}:
        return captured_n + 1
    if cap in {'Provisional', 'Draft', ''}:
        return captured_n
    return captured_n


def draft_workspace_identity(session, case_id: UUID, *, draft_status: str | None) -> dict:
    captured_n, captured_status = latest_captured_version(session, case_id)
    active = resolve_active_working_version_number(session, case_id, draft_status=draft_status)
    return {
        'logical_working_version_number': active,
        'latest_captured_version_number': captured_n,
        'latest_captured_version_status': captured_status,
    }