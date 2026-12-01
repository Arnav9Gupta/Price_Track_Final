from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from price_track.db.dependencies import price_session
from price_track.schemas.administration import (
    AdministrationMeta,
    ApprovalPolicyPayload,
    AssignmentsPayload,
    AuditPayload,
    DataImportPayload,
    PricingMasterPayload,
    SystemStatusPayload,
    UsersAccessPayload,
)
from price_track.security.dependencies import Principal, authenticated_principal
from price_track.services.administration import AdministrationService, administration_access_for_header

router = APIRouter(prefix='/administration', tags=['administration'], dependencies=[Depends(authenticated_principal)])


def _db_health(request: Request) -> dict | None:
    databases = request.app.state.databases
    checks = {}
    for label, engine, expected in (
        ('price_track', databases.price_engine, 'PriceTrack_Dev'),
        ('project_track', databases.project_engine, 'sandbox_project-track'),
    ):
        try:
            with engine.connect() as connection:
                connection.execute(text('SELECT 1'))
                actual = connection.scalar(text('SELECT DB_NAME()'))
            checks[label] = 'ok' if actual == expected else 'unavailable'
        except Exception:
            checks[label] = 'unavailable'
    overall = 'ok' if all(v == 'ok' for v in checks.values()) else 'unavailable'
    return {'status': overall, 'databases': checks}


@router.get('/access', response_model=dict)
def administration_access(
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    allowed = administration_access_for_header(session, principal)
    return {'allowed': allowed}


@router.get('/meta', response_model=AdministrationMeta)
def administration_meta(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).meta()


@router.get('/users-access', response_model=UsersAccessPayload)
def users_access(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).users_access()


@router.get('/assignments', response_model=AssignmentsPayload)
def assignments(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).assignments()


@router.get('/pricing-master', response_model=PricingMasterPayload)
def pricing_master(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).pricing_master()


@router.get('/approval-policy', response_model=ApprovalPolicyPayload)
def approval_policy(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).approval_policy()


@router.get('/data-import', response_model=DataImportPayload)
def data_import(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).data_import()


@router.get('/system-status', response_model=SystemStatusPayload)
def system_status(
    request: Request,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    return AdministrationService(session, principal).system_status(db_health=_db_health(request))


@router.get('/audit', response_model=AuditPayload)
def audit(principal: Principal = Depends(authenticated_principal), session=Depends(price_session)):
    return AdministrationService(session, principal).audit()