"""Case-scoped Step 6H agreement status and blocked write contracts."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from price_track.db.dependencies import price_session
from price_track.security.dependencies import authenticated_principal
from price_track.services.agreements import AgreementService

router = APIRouter(prefix='/pricing-cases/{case_id}/versions/{version_id}/agreement',
                   tags=['agreements'])


class ClientResponse(BaseModel):
    response: Literal['Accepted','Rejected','ChangesRequested']
    agreement_reference: str | None = Field(default=None,max_length=256)
    comments: str | None = Field(default=None,max_length=2000)


def service(principal=Depends(authenticated_principal),session=Depends(price_session)):
    return AgreementService(session,principal)


def run(call,*args):
    try:return call(*args)
    except SQLAlchemyError:raise HTTPException(503,'Agreement database unavailable') from None


@router.get('/status')
def status(case_id:UUID,version_id:UUID,svc=Depends(service)):
    return run(svc.status,case_id,version_id)


@router.get('/history')
def history(case_id:UUID,version_id:UUID,svc=Depends(service)):
    return run(svc.history,case_id,version_id)


@router.post('/responses')
def record(case_id:UUID,version_id:UUID,payload:ClientResponse,svc=Depends(service)):
    return run(svc.record,case_id,version_id,payload)


@router.post('/finalize')
def finalize(case_id:UUID,version_id:UUID,svc=Depends(service)):
    return run(svc.finalize,case_id,version_id)
