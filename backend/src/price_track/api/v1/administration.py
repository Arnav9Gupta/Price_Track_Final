from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text

from price_track.db.dependencies import price_session
from price_track.schemas.administration import (
    AdministrationMeta,
    ApprovalPolicyPayload,
    AssignmentSave,
    AssignmentsPayload,
    AuditPayload,
    ColaSave,
    DataImportPayload,
    FinancialPermissionSave,
    MasterRateSave,
    PricingMasterPayload,
    RegionalColaMasterPayload,
    SystemStatusPayload,
    UsersAccessPayload,
    VerticalGmMasterPayload,
    VerticalGmSave,
)
from price_track.security.dependencies import Principal, authenticated_principal
from price_track.services.administration import AdministrationService, administration_access_for_header
from price_track.services.administration_edits import AdministrationEditService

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
def pricing_master(
    delivery_side: str = Query(default='Onshore'),
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    return AdministrationService(session, principal).pricing_master(delivery_side=delivery_side)


@router.put('/users-access/financial-permissions')
def save_financial_permissions(
    body: FinancialPermissionSave,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    with session.begin():
        return AdministrationEditService(session, principal).save_financial_permissions(
            [row.model_dump() for row in body.updates],
        )


@router.put('/assignments')
def save_assignments(
    body: AssignmentSave,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    with session.begin():
        return AdministrationEditService(session, principal).save_assignments(
            [row.model_dump() for row in body.rows],
            confirm_pending=body.confirm_pending,
        )


@router.put('/pricing-master/rates')
def save_master_rates(
    body: MasterRateSave,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    with session.begin():
        return AdministrationEditService(session, principal).save_master_rates(
            body.delivery_side,
            [row.model_dump() for row in body.rates],
        )


@router.put('/pricing-master/cola')
def save_cola_rules(
    body: ColaSave,
    request: Request,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    from price_track.repositories.opportunities import OpportunityReader

    reader = OpportunityReader(request.app.state.databases.project_sessions)
    with session.begin():
        return AdministrationEditService(session, principal).save_cola_rules(
            [row.model_dump() for row in body.rules],
            opportunity_reader=reader,
        )


@router.get('/regional-cola', response_model=RegionalColaMasterPayload)
def regional_cola_master(
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    return AdministrationService(session, principal).regional_cola_master()


@router.get('/vertical-gm', response_model=VerticalGmMasterPayload)
def vertical_gm_master(
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    return AdministrationService(session, principal).vertical_gm_master()


@router.put('/vertical-gm')
def save_vertical_gm(
    body: VerticalGmSave,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    with session.begin():
        return AdministrationEditService(session, principal).save_vertical_gm_ratios(
            [row.model_dump() for row in body.rows],
        )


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