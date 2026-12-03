"""Renewal review — COLA table, utilization, Client Partner acknowledgement."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.repositories.opportunities import OpportunityReader
from price_track.security.dependencies import authenticated_principal
from price_track.services.renewal_review import RenewalReviewService

router = APIRouter(tags=['renewal-review'])


def _service(request: Request, session, principal) -> RenewalReviewService:
    reader = OpportunityReader(request.app.state.databases.project_sessions)
    return RenewalReviewService(session, principal, opportunity_reader=reader)


@router.get('/pricing-cases/{case_id}/renewal-review')
def get_renewal_review(
    case_id: UUID,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return _service(request, session, principal).get_workspace(case_id)


@router.post('/pricing-cases/{case_id}/renewal-review/mark-reviewed')
def mark_cola_reviewed(
    case_id: UUID,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return _service(request, session, principal).mark_reviewed(case_id)


@router.post('/pricing-cases/{case_id}/renewal-review/ensure-cola')
def ensure_renewal_cola(
    case_id: UUID,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    """Explicit idempotent working-draft COLA capture (not invoked from GET)."""
    with price_transaction(session):
        return _service(request, session, principal).ensure_working_draft_cola(case_id)


@router.post('/pricing-cases/{case_id}/renewal-review/evaluate-alerts')
def evaluate_renewal_alerts(
    case_id: UUID,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return _service(request, session, principal).evaluate_alerts(case_id)