"""Read-only local submit-preview staged diagnostics (no approval persistence)."""
from __future__ import annotations

import traceback
from dataclasses import dataclass
from typing import Any, Callable
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from price_track.diagnostics.approval_sql import (
    active_database_name,
    sqlalchemy_error_details,
)
from price_track.policies.governance_band import normalize_governance_bands
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.opportunities import OpportunityReader
from price_track.security.dependencies import Principal
from price_track.services.approval_submission import ApprovalSubmissionService, _preview_financial
from price_track.services.governance import select_band
from price_track.services.scenarios import current_revision


@dataclass
class StageResult:
    name: str
    ok: bool
    detail: str
    extra: dict[str, Any] | None = None


def _sql_error_report(exc: SQLAlchemyError, *, operation: str, sql_hint: str | None = None) -> str:
    details = sqlalchemy_error_details(exc)
    lines = [
        f'  operation: {operation}',
        f'  exc_type: {details["exc_type"]}',
        f'  sqlstate: {details["sqlstate"]!r}',
        f'  message: {details["message"]}',
    ]
    if sql_hint:
        lines.append(f'  sql_structure: {sql_hint}')
    lines.append('  traceback:')
    lines.extend('    ' + line for line in traceback.format_exception(type(exc), exc, exc.__traceback__))
    return '\n'.join(lines)


def _run_stage(name: str, fn: Callable[[], Any], *, sql_hint: str | None = None) -> tuple[StageResult, Any]:
    try:
        value = fn()
        return StageResult(name, True, 'ok', None), value
    except HTTPException as exc:
        return (
            StageResult(
                name,
                False,
                f'HTTP {exc.status_code}: {str(exc.detail)[:300]}',
                {'layer': 'application', 'status_code': exc.status_code},
            ),
            None,
        )
    except SQLAlchemyError as exc:
        return (
            StageResult(
                name,
                False,
                _sql_error_report(exc, operation=name, sql_hint=sql_hint),
                {'layer': 'database'},
            ),
            None,
        )
    except Exception as exc:
        return (
            StageResult(
                name,
                False,
                f'exc_type={type(exc).__name__} message={exc!s}\n{traceback.format_exc()}',
                {'layer': 'application'},
            ),
            None,
        )


def resolve_principal(session, email: str) -> Principal:
    row = session.execute(
        text(
            "SELECT id FROM dbo.auth_users WHERE LOWER(email)=:e AND status=N'active'",
        ),
        {'e': email.strip().lower()},
    ).mappings().first()
    if not row:
        raise HTTPException(401, 'Tech COE identity is not active in dbo.auth_users')
    user_id = UUID(str(row['id']))
    return Principal(user_id, frozenset(), email=email.strip().lower())


def run_submit_preview_diagnostics(
    *,
    case_id: UUID,
    email: str,
    price_sessions_factory,
    project_sessions_factory,
    emit: Callable[[str], None] | None = None,
) -> list[StageResult]:
    """Execute read-only approval preview stages against the configured database."""
    out = emit or print
    results: list[StageResult] = []
    halted = False

    def record(stage: StageResult) -> None:
        results.append(stage)
        mark = 'PASS' if stage.ok else 'FAIL'
        out(f'[{mark}] {stage.name}')
        if not stage.ok:
            out(stage.detail)
        elif stage.detail != 'ok':
            out(f'  {stage.detail}')
        if stage.extra:
            for key, value in stage.extra.items():
                out(f'  {key}={value}')

    with price_sessions_factory() as session:
        stage, db_name = _run_stage(
            'database_session_initialization',
            lambda: active_database_name(session),
            sql_hint='SELECT DB_NAME()',
        )
        record(stage)
        if not stage.ok:
            return results

        stage, principal = _run_stage(
            'authorized_principal_resolution',
            lambda: resolve_principal(session, email),
            sql_hint='SELECT id FROM dbo.auth_users ... active',
        )
        record(stage)
        if not stage.ok:
            return results

        reader = OpportunityReader(project_sessions_factory)
        svc = ApprovalSubmissionService(session, principal, opportunity_reader=reader)
        draft_row = None
        draft_id = None
        state = None
        revision = None
        version_row = None
        gov_rows: list = []
        _preview = None

        stage, draft_row = _run_stage(
            'working_draft_retrieval',
            lambda: svc.scope.repo.draft(case_id),
            sql_hint='SELECT ... FROM pt.working_draft WHERE case_id',
        )
        record(stage)
        if not stage.ok or not draft_row:
            if stage.ok and not draft_row:
                record(StageResult('working_draft_retrieval', False, 'No working draft row', None))
            return results

        stage, draft_id = _run_stage(
            'case_scope_read_authorization',
            lambda: svc.scope.scope(case_id, write=False),
            sql_hint='case access scope (read)',
        )
        record(stage)
        if not stage.ok:
            return results

        stage, state = _run_stage(
            'saved_revision_and_workspace_state',
            lambda: svc.scenarios.current_state(draft_id),
            sql_hint='scenario current_state aggregate',
        )
        record(stage)
        if not stage.ok:
            return results
        revision = current_revision(state)
        out(
            f'  saved_revision={state["draft"].get("saved_revision")!r} '
            f'current_revision={revision!r}',
        )

        stage, version_row = _run_stage(
            'captured_pricing_version_resolution',
            lambda: session.execute(
                text(
                    '''SELECT TOP (1) version_id, version_number, version_status, captured_draft_revision
                       FROM pt.pricing_version
                       WHERE case_id=:c AND source_draft_id=:d AND captured_draft_revision=:r
                       ORDER BY version_number DESC''',
                ),
                {'c': str(case_id), 'd': str(draft_id), 'r': revision},
            ).mappings().first(),
            sql_hint='SELECT TOP (1) ... pt.pricing_version ... captured_draft_revision',
        )
        record(stage)
        if not stage.ok:
            return results
        if not version_row:
            record(
                StageResult(
                    'captured_pricing_version_resolution',
                    False,
                    'No captured pricing_version for current saved revision',
                    {'hint': 'Run Save draft to capture a revision before submit-preview'},
                ),
            )
            return results
        out(
            f'  version_id={version_row["version_id"]} '
            f'status={version_row.get("version_status")!r}',
        )

        writes = ApprovalWriteRepository(session)
        stage, contract_ok = _run_stage(
            'approval_persist_contract_verification',
            lambda: writes.contract_available(),
            sql_hint='sys catalog + provisional_contract + approval_request tables',
        )
        record(stage)
        if stage.ok:
            out(f'  contract_available={contract_ok}')

        stage, _preview = _run_stage(
            'provisional_financial_snapshot',
            lambda: svc._load_snapshot_preview(str(version_row['version_id'])),
            sql_hint='SELECT preview_json FROM pt.version_provisional_result',
        )
        record(stage)
        if not stage.ok:
            halted = True

        stage, gov_rows = _run_stage(
            'governance_effective_versions',
            lambda: svc.governance.effective_versions(),
            sql_hint='SELECT ... pt.governance_version (excludes placeholder 9001)',
        )
        record(stage)
        if stage.ok:
            nums = [dict(r).get('version_number') for r in gov_rows]
            target = [r for r in gov_rows if dict(r).get('version_number') == 9003]
            record(
                StageResult(
                    'governance_effective_versions',
                    True,
                    f'effective_version_numbers={nums!r}',
                    {'governance_9003_present': bool(target)},
                ),
            )
            if len(gov_rows) != 1:
                record(
                    StageResult(
                        'governance_9003_readiness',
                        False,
                        f'Expected exactly one effective governance version; found {len(gov_rows)}',
                        None,
                    ),
                )
                halted = True
            elif not target:
                record(
                    StageResult(
                        'governance_9003_readiness',
                        False,
                        'Effective governance version 9003 not found among active versions',
                        None,
                    ),
                )
                halted = True
            else:
                record(StageResult('governance_9003_readiness', True, 'ok', None))

        if not halted and gov_rows and len(gov_rows) == 1:
            gid = UUID(str(dict(gov_rows[0])['governance_version_id']))

            stage, bands = _run_stage(
                'governance_band_catalog',
                lambda: svc.governance.bands(gid),
                sql_hint='SELECT ... pt.governance_band (+ optional gm_*_inclusive)',
            )
            record(stage)
            if stage.ok and _preview is not None:
                case_row = svc._case_header_row(case_id)
                revenue = svc._opportunity_amount(case_row.get('opportunity_id') if case_row else None)
                gm = _preview_financial(_preview).get('total_projected_gm_pct')
                stage_band, band = _run_stage(
                    'approval_band_selection',
                    lambda: select_band(
                        normalize_governance_bands([dict(r) for r in bands]),
                        revenue,
                        gm,
                    ),
                    sql_hint='in-memory select_band (governance 9003 bands)',
                )
                record(stage)
                if stage_band.ok and band is not None:
                    stage_appr, approvers = _run_stage(
                        'reviewer_resolution',
                        lambda: svc.governance.approvers(band['band_id']),
                        sql_hint='SELECT ... pt.governance_band_approver',
                    )
                    record(stage_appr)
                    if stage_appr.ok:
                        record(
                            StageResult(
                                'reviewer_resolution',
                                True,
                                f'sequence_len={len(list(approvers))}',
                                None,
                            ),
                        )

        stage, preview_payload = _run_stage(
            'submit_preview_service_preview',
            lambda: svc.preview(case_id),
            sql_hint='ApprovalSubmissionService.preview (read-only)',
        )
        record(stage)
        if stage.ok and isinstance(preview_payload, dict):
            record(
                StageResult(
                    'final_preview_readiness',
                    bool(preview_payload.get('ready')),
                    f'ready={preview_payload.get("ready")} blockers={preview_payload.get("blockers")}',
                    {'low_cm_warning': preview_payload.get('low_cm_warning')},
                ),
            )
        return results