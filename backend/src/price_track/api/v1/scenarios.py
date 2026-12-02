"""Current Draft is not a saved scenario. No write endpoint implicitly applies."""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from price_track.db.dependencies import price_session
from price_track.security.dependencies import authenticated_principal
from price_track.schemas.scenarios import ScenarioCreate, ScenarioSave, RevisionRequest, ScenarioView, ScenarioHeader, ScenarioComparison
from price_track.repositories.opportunities import OpportunityReader
from price_track.services.scenarios import ScenarioService

router=APIRouter(prefix='/pricing-cases/{case_id}/scenarios',tags=['scenarios'])

def service(
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    reader = OpportunityReader(request.app.state.databases.project_sessions)
    return ScenarioService(session, principal, opportunity_reader=reader)

def run(call,*args):
    try:return call(*args)
    except SQLAlchemyError:raise HTTPException(503,'Scenario database unavailable') from None
    except ValidationError:raise HTTPException(409,'Stored scenario inputs are inconsistent') from None

@router.get('',response_model=list[ScenarioHeader])
def list_scenarios(case_id:UUID,svc=Depends(service)):
    return run(svc.list,case_id)

@router.post('',status_code=201,response_model=ScenarioView)
def create_scenario(case_id:UUID,payload:ScenarioCreate,svc=Depends(service)):
    return run(svc.create,case_id,payload)

@router.get('/compare',response_model=ScenarioComparison)
def compare_scenarios(case_id:UUID,left:str=Query(...),right:str=Query(...),svc=Depends(service)):
    for value in (left,right):
        if value!='current':
            try:UUID(value)
            except ValueError:raise HTTPException(422,'Comparison selector must be current or a scenario UUID') from None
    return run(svc.compare,case_id,left,right)

@router.get('/{scenario_id}',response_model=ScenarioView)
def view_scenario(case_id:UUID,scenario_id:UUID,svc=Depends(service)):
    return run(svc.view,case_id,scenario_id)

@router.patch('/{scenario_id}',response_model=ScenarioView)
def update_scenario(case_id:UUID,scenario_id:UUID,payload:ScenarioSave,svc=Depends(service)):
    return run(svc.save,case_id,scenario_id,payload)

@router.post('/{scenario_id}/save',response_model=ScenarioView)
def save_scenario(case_id:UUID,scenario_id:UUID,payload:ScenarioSave,svc=Depends(service)):
    return run(svc.save,case_id,scenario_id,payload)

@router.post('/{scenario_id}/apply')
def apply_scenario(case_id:UUID,scenario_id:UUID,payload:RevisionRequest,svc=Depends(service)):
    return run(svc.apply,case_id,scenario_id,payload.expected_revision)

@router.delete('/{scenario_id}',status_code=204)
def delete_scenario(case_id:UUID,scenario_id:UUID,payload:RevisionRequest,svc=Depends(service)):
    run(svc.delete,case_id,scenario_id,payload.expected_revision)
    return Response(status_code=204)
