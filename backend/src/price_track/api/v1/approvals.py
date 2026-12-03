"""Case-scoped approval reads and explicit blocked write contracts."""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.dependencies import price_session
from price_track.diagnostics.approval_sql import (
    active_database_name,
    log_sqlalchemy_failure,
    log_unhandled_preview_failure,
)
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
    reader = OpportunityReader(request.app.state.databases.project_sessions)
    return ApprovalService(session, principal, opportunity_reader=reader)


def run(call, *args, session=None, case_id=None):
    try:
        return call(*args)
    except SQLAlchemyError as exc:
        log_sqlalchemy_failure(
            log,
            operation=getattr(call, '__name__', str(call)),
            case_id=case_id or (args[0] if args else None),
            session=session,
            exc=exc,
        )
        raise HTTPException(503, 'Approval database unavailable') from None


# --- Static path segments (must register before /{request_id:uuid}) ---

@router.get('/readiness')
def readiness(case_id: UUID, svc=Depends(service)):
    return run(svc.readiness, case_id)


@router.get('/submit-preview')
def submit_preview(
    case_id: UUID,
    request: Request,
    svc=Depends(service),
    session=Depends(price_session),
):
    configured_db = getattr(getattr(request.app.state, 'settings', None), 'price_track_database', None)
    active_db = active_database_name(session)
    log.info(
        'submit_preview_http case_id=%s configured_database=%s session_database=%s',
        case_id,
        configured_db,
        active_db,
    )
    try:
        out = run(svc.submit_preview, case_id, session=session, case_id=case_id)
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
        log_unhandled_preview_failure(log, case_id=case_id, session=session, exc=exc)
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