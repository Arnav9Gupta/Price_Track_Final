from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.dependencies import price_session
from price_track.repositories.opportunities import OpportunityReader
from price_track.schemas.financial import FinancialCalculateRequest, FinancialPreview
from price_track.security.dependencies import authenticated_principal
from price_track.services.financial import FinancialService

router = APIRouter(tags=['financial'])


def _financial_service(request: Request, session, principal) -> FinancialService:
    reader = OpportunityReader(request.app.state.databases.project_sessions)
    return FinancialService(session, principal, opportunity_reader=reader)


@router.get('/pricing-cases/{case_id}/draft/financial-summary', response_model=FinancialPreview)
def financial_summary(
    case_id: UUID,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    try:
        return _financial_service(request, session, principal).preview(case_id)
    except SQLAlchemyError:
        raise HTTPException(503, 'Financial data unavailable') from None
    except ValidationError:
        raise HTTPException(422, 'Invalid financial draft inputs') from None


@router.post('/pricing-cases/{case_id}/draft/financial-calculate', response_model=FinancialPreview)
def financial_calculate_staged(
    case_id: UUID,
    body: FinancialCalculateRequest,
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    try:
        lines = []
        for line in body.resources:
            row = line.model_dump()
            resource_id = row.pop('draft_resource_id', None) or uuid4()
            lines.append(dict(draft_resource_id=resource_id, **row))
        return _financial_service(request, session, principal).calculate_staged(
            case_id,
            hours_per_month=body.hours_per_month,
            resource_lines=lines,
        )
    except SQLAlchemyError:
        raise HTTPException(503, 'Financial data unavailable') from None
    except ValidationError:
        raise HTTPException(422, 'Invalid staged financial inputs') from None
