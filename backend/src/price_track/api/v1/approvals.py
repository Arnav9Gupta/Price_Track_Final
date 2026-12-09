"""Case-scoped approval reads and explicit blocked write contracts."""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.dependencies import price_session
from price_track.diagnostics.approval_sql import (
    active_database_name,
    development_503_detail,
    log_sqlalchemy_failure,
    log_unhandled_preview_failure,
)
from price_track.diagnostics.request_trace import trace_enabled, trace_event, trace_exception
from price_track.repositories.opportunities import OpportunityReader
from price_track.security.dependencies import authenticated_principal
from price_track.services.approvals import ApprovalService


class ApprovalDecisionBody(BaseModel):
    comments: str | None = Field(default=None, max_length=2000)


router = APIRouter(prefix='/pricing-cases/{case_id}/approvals', tags=['approvals'])
log = logging.getLogger('price_track.api.approvals')


def service(
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    settings = getattr(request.app.state, 'settings', None)
    app_env = getattr(settings, 'app_env', None) if settings else None
    request_id = getattr(request.state, 'request_id', None)
    submit_preview = '/approvals/submit-preview' in request.url.path
    if trace_enabled(app_env) and submit_preview:
        trace_event(
            event='approval_service_dep_start',
            request_id=request_id,
            app_env=app_env,
            hypothesis_id='B',
            configured_database=getattr(settings, 'price_track_database', None),
        )
    try:
        reader = OpportunityReader(request.app.state.databases.project_sessions)
        svc = ApprovalService(session, principal, opportunity_reader=reader)
    except Exception as exc:
        if trace_enabled(app_env) and submit_preview:
            trace_exception(
                request_id=request_id,
                phase='approval_service_construct',
                exc=exc,
                app_env=app_env,
                hypothesis_id='B',
            )
        raise
    if trace_enabled(app_env) and submit_preview:
        contract_ok = None
        if getattr(svc, '_sql_writes', None):
            try:
                contract_ok = svc._sql_writes.contract_available()
            except Exception as probe_exc:
                trace_exception(
                    request_id=request_id,
                    phase='approval_service_contract_probe',
                    exc=probe_exc,
                    app_env=app_env,
                    hypothesis_id='B',
                )
        trace_event(
            event='approval_service_dep_ok',
            request_id=request_id,
            app_env=app_env,
            hypothesis_id='B',
            contract_available=contract_ok,
        )
    return svc


def run(call, *args, session=None, case_id=None, development_detail=False):
    operation = getattr(call, '__name__', str(call))
    try:
        return call(*args)
    except SQLAlchemyError as exc:
        log_sqlalchemy_failure(
            log,
            operation=operation,
            case_id=case_id or (args[0] if args else None),
            session=session,
            exc=exc,
        )
        detail: str | dict = (
            development_503_detail(exc, operation=operation)
            if development_detail
            else 'Approval database unavailable'
        )
        raise HTTPException(503, detail) from None


# --- Static path segments (must register before /{request_id:uuid}) ---

@router.get('/readiness')
def readiness(case_id: UUID, svc=Depends(service)):
    return run(svc.readiness, case_id)


@router.get('/submit-preview')
def submit_preview(
    case_id: UUID,
    request: Request,
    svc=Depends(service),
):
    settings = getattr(request.app.state, 'settings', None)
    app_env = getattr(settings, 'app_env', None) if settings else None
    request_id = getattr(request.state, 'request_id', None)
    configured_db = getattr(settings, 'price_track_database', None)
    preview_session = getattr(svc, 'session', None)
    active_db = active_database_name(preview_session) if preview_session is not None else None
    if trace_enabled(app_env):
        trace_event(
            event='submit_preview_handler_enter',
            request_id=request_id,
            app_env=app_env,
            hypothesis_id='C',
            case_id=str(case_id),
            configured_database=configured_db,
            session_database=active_db,
        )
    log.info(
        'submit_preview_http case_id=%s request_id=%s configured_database=%s session_database=%s',
        case_id,
        request_id,
        configured_db,
        active_db,
    )
    try:
        out = run(
            svc.submit_preview,
            case_id,
            session=preview_session,
            case_id=case_id,
            development_detail=(app_env == 'development'),
        )
        if isinstance(out, dict):
            log.info(
                'submit_preview_http_ok case_id=%s ready=%s blockers=%s',
                case_id,
                out.get('ready'),
                len(out.get('blockers') or []),
            )
        return out
    except HTTPException as exc:
        detail = exc.detail
        detail_snip = (
            str(detail)[:240]
            if not isinstance(detail, (dict, list))
            else str(detail)[:240]
        )
        log.warning(
            'submit_preview_http_status case_id=%s status=%s detail=%s',
            case_id,
            exc.status_code,
            detail_snip,
        )
        raise
    except Exception as exc:
        log_unhandled_preview_failure(log, case_id=case_id, session=preview_session, exc=exc)
        raise


@router.get('/history')
def history(case_id: UUID, svc=Depends(service)):
    return run(svc.history, case_id)


@router.get('/versions/{version_number}')
def detail_for_version(case_id: UUID, version_number: int, svc=Depends(service)):
    if version_number < 1:
        raise HTTPException(422, 'Invalid version number')
    return run(svc.detail_for_version, case_id, version_number)


@router.get('/pending')
def pending(case_id: UUID, svc=Depends(service)):
    return run(svc.pending, case_id)


@router.post('/submit')
def submit(case_id: UUID, svc=Depends(service)):
    return run(svc.blocked_action, case_id, 'submit', None, None)


@router.post('/resubmit')
def resubmit(case_id: UUID, svc=Depends(service)):
    return run(svc.blocked_action, case_id, 'resubmit', None, None)


# --- Dynamic approval request (UUID path converter; not plain string) ---

@router.get('/{request_id:uuid}')
def detail(case_id: UUID, request_id: UUID, svc=Depends(service)):
    return run(svc.detail, case_id, request_id)


@router.post('/{request_id:uuid}/approve')
def approve(
    case_id: UUID,
    request_id: UUID,
    svc=Depends(service),
    payload: ApprovalDecisionBody = ApprovalDecisionBody(),
):
    return run(svc.blocked_action, case_id, 'approve', request_id, payload.comments)


@router.post('/{request_id:uuid}/reject')
def reject(
    case_id: UUID,
    request_id: UUID,
    svc=Depends(service),
    payload: ApprovalDecisionBody = ApprovalDecisionBody(),
):
    return run(svc.blocked_action, case_id, 'reject', request_id, payload.comments)


@router.post('/{request_id:uuid}/request-changes')
def request_changes(
    case_id: UUID,
    request_id: UUID,
    svc=Depends(service),
    payload: ApprovalDecisionBody = ApprovalDecisionBody(),
):
    return run(svc.blocked_action, case_id, 'request_changes', request_id, payload.comments)