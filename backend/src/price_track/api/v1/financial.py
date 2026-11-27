from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from pydantic import ValidationError
from price_track.db.dependencies import price_session
from price_track.security.dependencies import authenticated_principal
from price_track.schemas.financial import FinancialPreview
from price_track.services.financial import FinancialService

router=APIRouter(tags=['financial'])

@router.get('/pricing-cases/{case_id}/draft/financial-summary',response_model=FinancialPreview)
def financial_summary(case_id:UUID,principal=Depends(authenticated_principal),session=Depends(price_session)):
    try:return FinancialService(session,principal).preview(case_id)
    except SQLAlchemyError:raise HTTPException(503,'Financial data unavailable') from None
    except ValidationError:raise HTTPException(422,'Invalid financial draft inputs') from None
