"""HR employee cost request workspace (read-heavy GET; gated POST)."""
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.security.dependencies import authenticated_principal
from price_track.services.hr_employee_cost import HrEmployeeCostService

router = APIRouter(tags=['hr-employee-cost'])


class HrEmployeeCostSaveBody(BaseModel):
    employees: list[dict] = Field(default_factory=list)
    hr_comments: str | None = Field(default=None, max_length=4000)
    documents: list[dict] = Field(default_factory=list)


@router.get('/pricing-cases/{case_id}/hr-employee-cost')
def get_hr_employee_cost_workspace(
    case_id: UUID,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return HrEmployeeCostService(session, principal).get_workspace(case_id)


@router.post('/pricing-cases/{case_id}/hr-employee-cost/save-draft')
def save_hr_employee_cost_draft(
    case_id: UUID,
    payload: HrEmployeeCostSaveBody,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return HrEmployeeCostService(session, principal).save_draft(case_id, payload.model_dump())


@router.post('/pricing-cases/{case_id}/hr-employee-cost/submit')
def submit_hr_employee_cost(
    case_id: UUID,
    payload: HrEmployeeCostSaveBody,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        return HrEmployeeCostService(session, principal).submit_details(case_id, payload.model_dump())