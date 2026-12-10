"""Authorized abandon of unsubmitted blocked Provisional captures (requires P3 SQL contract)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text

from price_track.repositories.versions import VersionRepository
from price_track.services.financial_snapshot import financial_snapshot_readiness

SESSION_CONTEXT_KEY = 'pt_allow_provisional_abandon'
P3_CONTRACT_FN = 'pt.fn_p3_abandon_contract_active'
P3_INCOMPLETE_FN = 'pt.fn_provisional_snapshot_incomplete'
P3_ABANDON_PROC = 'pt.sp_abandon_unsubmitted_provisional_capture'


def _sql_object_exists(session, object_name: str, type_code: str) -> bool:
    probe = getattr(session, 'scalar', None)
    if not callable(probe):
        return False
    return bool(
        probe(
            text(
                'SELECT CASE WHEN OBJECT_ID(:name, :typ) IS NULL THEN 0 ELSE 1 END',
            ),
            {'name': object_name, 'typ': type_code},
        ),
    )


def abandon_provisional_contract(session) -> bool:
    """True when the deployed P3 abandon contract is active."""
    if not _sql_object_exists(session, P3_CONTRACT_FN, 'FN'):
        return False
    active = session.scalar(text(f'SELECT {P3_CONTRACT_FN}()'))
    return bool(active)


def _invalidate_session_connection(session) -> None:
    """Prevent a connection returning to the pool with recovery session context enabled."""
    for attr in ('invalidate', 'close'):
        target = getattr(session, attr, None)
        if callable(target):
            try:
                target()
                return
            except Exception:
                continue
    connection = getattr(session, 'connection', None)
    if callable(connection):
        try:
            conn = connection()
            invalidate = getattr(conn, 'invalidate', None)
            if callable(invalidate):
                invalidate()
        except Exception:
            pass


def _scalar_incomplete_from_db(session, raw_preview, raw_blockers) -> bool | None:
    if not _sql_object_exists(session, P3_INCOMPLETE_FN, 'FN'):
        return None
    result = session.scalar(
        text(f'SELECT {P3_INCOMPLETE_FN}(:p, :b)'),
        {'p': raw_preview, 'b': raw_blockers},
    )
    return bool(result)


def provisional_snapshot_incomplete_python(
    raw_preview: str | None,
    raw_blockers: str | None,
) -> bool:
    """
    Parity fallback for pt.fn_provisional_snapshot_incomplete when the function is not deployed.
    True = confirmed incomplete (abandon-eligible). False = complete or ambiguous (manual review).
    """
    if raw_blockers is not None:
        try:
            parsed_blockers = json.loads(raw_blockers)
        except ValueError:
            return False
        if isinstance(parsed_blockers, list) and any(str(v).strip() for v in parsed_blockers if v):
            return True

    if not raw_preview:
        return True

    try:
        parsed = json.loads(raw_preview)
    except ValueError:
        return True

    if not isinstance(parsed, dict):
        return True

    if str(parsed.get('status') or '').lower() == 'blocked':
        return True
    if str(parsed.get('preview_available') or '').lower() == 'false':
        return True

    preview_blockers = _collect_preview_blockers_from_dict(parsed)
    if preview_blockers:
        return True

    normalized, readiness_blockers = financial_snapshot_readiness(parsed)
    if normalized is not None:
        return bool(readiness_blockers)

    partial_shape = any(
        parsed.get(key) is not None
        for key in (
            'provisional_total_revenue',
            'total_revenue',
            'financial_preview',
            'regions',
            'provisional_regions',
        )
    )
    if partial_shape:
        return True
    return False


def _collect_preview_blockers_from_dict(parsed: dict) -> list[str]:
    blockers: list[str] = []
    nested = parsed.get('financial_preview')
    sources = [parsed]
    if isinstance(nested, dict):
        sources.append(nested)
    for item in sources:
        values = item.get('blockers')
        if isinstance(values, list):
            blockers.extend(str(v) for v in values if v)
    return list(dict.fromkeys(blockers))


def provisional_capture_incomplete(session, version_id: str) -> bool:
    raw_preview = session.scalar(
        text('SELECT preview_json FROM pt.version_provisional_result WHERE version_id=:v'),
        {'v': version_id},
    )
    raw_blockers = session.scalar(
        text('SELECT blockers_json FROM pt.version_provisional_result WHERE version_id=:v'),
        {'v': version_id},
    )
    db_flag = _scalar_incomplete_from_db(session, raw_preview, raw_blockers)
    if db_flag is not None:
        return db_flag
    return provisional_snapshot_incomplete_python(raw_preview, raw_blockers)


def _parse_blockers(raw_blockers: str | None) -> list[str]:
    if not raw_blockers:
        return []
    try:
        parsed = json.loads(raw_blockers)
    except ValueError:
        return ['blockers_json_invalid']
    if isinstance(parsed, list):
        return [str(x) for x in parsed if x]
    return []


def _notification_dependency(session, version_id: str) -> bool:
    if not _sql_object_exists(session, 'pt.notification_event', 'U'):
        return False
    return bool(
        session.scalar(
            text('SELECT TOP (1) 1 FROM pt.notification_event WHERE version_id=:v'),
            {'v': version_id},
        ),
    )


_ELIGIBLE_ROW_SQL = '''
    SELECT
        pv.version_id,
        pv.version_number,
        pv.version_status,
        pv.captured_draft_revision,
        pv.case_id,
        pv.source_draft_id,
        vpr.financial_status,
        vpr.blockers_json,
        vpr.preview_json
    FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
    LEFT JOIN pt.version_provisional_result AS vpr WITH (UPDLOCK, HOLDLOCK)
        ON vpr.version_id = pv.version_id
    WHERE pv.version_id = :v
      AND pv.case_id = :c
      AND pv.source_draft_id = :d
      AND pv.version_status = N'Provisional'
      AND pv.submitted_at IS NULL
      AND NOT EXISTS (SELECT 1 FROM pt.approval_request ar WHERE ar.version_id = pv.version_id)
      AND NOT EXISTS (
          SELECT 1 FROM pt.approval_step s
          INNER JOIN pt.approval_request ar ON ar.approval_request_id = s.approval_request_id
          WHERE ar.version_id = pv.version_id
      )
      AND NOT EXISTS (SELECT 1 FROM pt.version_financial_result fr WHERE fr.version_id = pv.version_id)
'''


def find_abandonable_provisional_rows(session, *, case_id: UUID, draft_id: UUID) -> list[dict]:
    if not abandon_provisional_contract(session):
        return []
    rows = session.execute(
        text(
            '''
            SELECT pv.version_id, pv.version_number, pv.version_status,
                   pv.captured_draft_revision, pv.submitted_at
            FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
            WHERE pv.case_id = :c
              AND pv.source_draft_id = :d
              AND pv.version_status = N'Provisional'
              AND pv.submitted_at IS NULL
              AND NOT EXISTS (
                  SELECT 1 FROM pt.approval_request AS ar WHERE ar.version_id = pv.version_id
              )
              AND NOT EXISTS (
                  SELECT 1 FROM pt.version_financial_result AS fr WHERE fr.version_id = pv.version_id
              )
            ORDER BY pv.version_number
            ''',
        ),
        {'c': str(case_id), 'd': str(draft_id)},
    ).mappings().all()
    out: list[dict] = []
    for row in rows:
        vid = str(row['version_id'])
        if _notification_dependency(session, vid):
            continue
        if provisional_capture_incomplete(session, vid):
            out.append(dict(row))
    return out


def abandon_unsubmitted_provisional(
    session,
    *,
    case_id: UUID,
    draft_id: UUID,
    version_id: str,
) -> dict[str, Any]:
    """Delete one eligible blocked capture via P3 stored procedure; returns audit metadata."""
    if not abandon_provisional_contract(session):
        raise RuntimeError(
            'Provisional abandon contract is not deployed (step6g_p3_abandon_unsubmitted_provisional_apply.sql)',
        )
    if not _sql_object_exists(session, P3_ABANDON_PROC, 'P'):
        raise RuntimeError(
            'P3 stored procedure pt.sp_abandon_unsubmitted_provisional_capture is not deployed',
        )

    VersionRepository(session).lock_case(case_id)

    row = session.execute(
        text(_ELIGIBLE_ROW_SQL),
        {'v': version_id, 'c': str(case_id), 'd': str(draft_id)},
    ).mappings().first()
    if not row:
        raise ValueError('Version is not eligible for unsubmitted provisional abandon (scope or state)')

    if _notification_dependency(session, version_id):
        raise ValueError('Version has downstream notification dependencies')

    if not provisional_capture_incomplete(session, version_id):
        raise ValueError('Complete provisional financial snapshot cannot be abandoned')

    audit = {
        'version_id': version_id,
        'version_number': int(row['version_number']),
        'captured_draft_revision': row.get('captured_draft_revision'),
        'financial_status': row.get('financial_status') or 'Blocked',
        'financial_blockers': _parse_blockers(row.get('blockers_json')),
    }

    try:
        session.execute(
            text(
                f'''
                EXEC {P3_ABANDON_PROC}
                    @version_id = :v,
                    @case_id = :c,
                    @source_draft_id = :d
                ''',
            ),
            {'v': version_id, 'c': str(case_id), 'd': str(draft_id)},
        )
    except Exception:
        _invalidate_session_connection(session)
        raise

    return audit