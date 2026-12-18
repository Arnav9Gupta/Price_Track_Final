"""Current Draft is not a saved scenario. No write endpoint implicitly applies."""
import logging
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from price_track.db.dependencies import price_session
from price_track.diagnostics.approval_sql import log_sqlalchemy_failure
from price_track.security.dependencies import authenticated_principal
from price_track.schemas.scenarios import ScenarioCreate, ScenarioSave, RevisionRequest, ScenarioView, ScenarioHeader, ScenarioComparison
from price_track.repositories.opportunities import OpportunityReader
from price_track.services.scenarios import ScenarioService

router=APIRouter(prefix='/pricing-cases/{case_id}/scenarios',tags=['scenarios'])
log = logging.getLogger('price_track.api.scenarios')

def service(
    request: Request,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    reader = OpportunityReader(request.app.state.databases.project_sessions)
    return ScenarioService(session, principal, opportunity_reader=reader)

def run(
    call,
    *args,
    session=None,
    case_id=None,
    request_id=None,
):
    operation = f'scenario_{getattr(call, "__name__", "operation")}'
    try:
        return call(*args)
    except HTTPException:
        raise
    except IntegrityError as exc:
        log_sqlalchemy_failure(
            log,
            operation=operation,
            case_id=case_id or (args[0] if args else None),
            session=session,
            exc=exc,
            request_id=request_id,
            stage=f'{operation}_integrity',
        )
        log.warning(
            'Failed scenario operation (integrity). operation=%s case_id=%s request_id=%s',
            operation,
            case_id or (args[0] if args else None),
            request_id,
        )
        raise HTTPException(409, 'Scenario input conflict') from None
    except SQLAlchemyError as exc:
        log_sqlalchemy_failure(
            log,
            operation=operation,
            case_id=case_id or (args[0] if args else None),
            session=session,
            exc=exc,
            request_id=request_id,
            stage=operation,
        )
        log.error(
            'Failed scenario operation. operation=%s case_id=%s request_id=%s',
            operation,
            case_id or (args[0] if args else None),
            request_id,
        )
        raise HTTPException(503, 'Scenario database unavailable') from None
    except ValidationError:
        raise HTTPException(409, 'Stored scenario inputs are inconsistent') from None

def _trace(request: Request | None):
    if request is None:
        return None
    return getattr(request.state, 'request_id', None)

@router.get('',response_model=list[ScenarioHeader])
def list_scenarios(case_id: UUID, request: Request, svc=Depends(service)):
    return run(svc.list, case_id, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.post('',status_code=201,response_model=ScenarioView)
def create_scenario(case_id: UUID, payload: ScenarioCreate, request: Request, svc=Depends(service)):
    return run(svc.create, case_id, payload, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.get('/compare',response_model=ScenarioComparison)
def compare_scenarios(
    case_id: UUID,
    request: Request,
    left: str = Query(...),
    right: str = Query(...),
    svc=Depends(service),
):
    for value in (left,right):
        if value!='current':
            try:UUID(value)
            except ValueError:raise HTTPException(422,'Comparison selector must be current or a scenario UUID') from None
    return run(svc.compare, case_id, left, right, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.get('/{scenario_id}',response_model=ScenarioView)
def view_scenario(case_id: UUID, scenario_id: UUID, request: Request, svc=Depends(service)):
    return run(svc.view, case_id, scenario_id, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.patch('/{scenario_id}',response_model=ScenarioView)
def update_scenario(case_id: UUID, scenario_id: UUID, payload: ScenarioSave, request: Request, svc=Depends(service)):
    return run(svc.save, case_id, scenario_id, payload, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.post('/{scenario_id}/save',response_model=ScenarioView)
def save_scenario(case_id: UUID, scenario_id: UUID, payload: ScenarioSave, request: Request, svc=Depends(service)):
    return run(svc.save, case_id, scenario_id, payload, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.post('/{scenario_id}/apply')
def apply_scenario(case_id: UUID, scenario_id: UUID, payload: RevisionRequest, request: Request, svc=Depends(service)):
    return run(svc.apply, case_id, scenario_id, payload.expected_revision, session=svc.session, case_id=case_id, request_id=_trace(request))

@router.delete('/{scenario_id}',status_code=204)
def delete_scenario(case_id: UUID, scenario_id: UUID, payload: RevisionRequest, request: Request, svc=Depends(service)):
    run(svc.delete, case_id, scenario_id, payload.expected_revision, session=svc.session, case_id=case_id, request_id=_trace(request))
    return Response(status_code=204)