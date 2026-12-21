import logging
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.exc import SQLAlchemyError
from price_track.db.dependencies import price_session
from price_track.repositories.opportunities import OpportunityReader
from price_track.repositories.cases import CaseRepository
from price_track.schemas.cases import CaseDashboardContext, Opportunity, CreateCase, PricingCase, PricingCaseLiveSummary
from price_track.services.case_dashboard import CaseDashboardService
from price_track.services.live_pricing_cases import LivePricingCaseService
from price_track.security.case_permissions import PRICING_CASE_CREATE
from price_track.security.dependencies import authenticated_principal, require_permission, Principal

require_pricing_case_create = require_permission(PRICING_CASE_CREATE)
from price_track.services.cases import CaseService
from price_track.services.drafts import DraftSaveService
from price_track.schemas.drafts import (
    CreateRevisionRequest,
    CreateRevisionResult,
    DraftRevisionResult,
    SaveDraftRequest,
    SaveDraftResult,
    WorkingDraftReopenResult,
)
from price_track.services.case_events import CaseEventReadService
from price_track.services.working_draft_create_revision import WorkingDraftCreateRevisionService
from price_track.services.working_draft_revise import WorkingDraftReviseService
from price_track.db.transactions import price_transaction
from price_track.services.approved_quote import ApprovedQuoteReadService
from price_track.services.resources import ResourceService

router=APIRouter(dependencies=[Depends(authenticated_principal)])

@router.get('/pricing-cases/{case_id}/draft/revision',response_model=DraftRevisionResult)
def draft_revision(case_id: UUID,request: Request,principal: Principal=Depends(authenticated_principal),
                   session=Depends(price_session)):
    svc = DraftSaveService(session, principal)
    svc.opportunity_reader = OpportunityReader(request.app.state.databases.project_sessions)
    result = svc.revision(case_id, request_id=getattr(request.state, 'request_id', None))
    from price_track.security.financial_guard import FinancialGuard

    guard = FinancialGuard(session, principal)
    calc = result.get('saved_calculation')
    if calc is not None and hasattr(calc, 'model_dump'):
        calc = calc.model_dump()
    if calc and isinstance(calc, dict) and calc.get('financial_preview') and not guard.can_view_costs():
        calc = dict(calc)
        calc['financial_preview'] = guard.redact_financial_preview(calc['financial_preview'])
        result['saved_calculation'] = calc
    return result

@router.post('/pricing-cases/{case_id}/draft/save',response_model=SaveDraftResult)
def save_draft(case_id: UUID,payload: SaveDraftRequest,request: Request,
               principal: Principal=Depends(authenticated_principal),session=Depends(price_session)):
    svc = DraftSaveService(session, principal)
    svc.opportunity_reader = OpportunityReader(request.app.state.databases.project_sessions)
    return svc.save(
        case_id,
        payload.expected_revision,
        request_id=getattr(request.state, 'request_id', None),
        bench_loading_pct=payload.bench_loading_pct,
    )

@router.post('/pricing-cases/{case_id}/draft/reopen', response_model=WorkingDraftReopenResult)
def reopen_working_draft(
    case_id: UUID,
    request: Request,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    """Reopen a Locked Working Draft for revision; does not modify historical pricing versions."""
    svc = WorkingDraftReviseService(session, principal)
    svc.opportunity_reader = OpportunityReader(request.app.state.databases.project_sessions)
    return svc.reopen(case_id)


@router.post('/pricing-cases/{case_id}/draft/create-revision', response_model=CreateRevisionResult)
def create_pricing_revision(
    case_id: UUID,
    payload: CreateRevisionRequest,
    request: Request,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    """Copy a captured Returned/Approved version into the Working Draft as the next logical revision."""
    svc = WorkingDraftCreateRevisionService(session, principal)
    svc.opportunity_reader = OpportunityReader(request.app.state.databases.project_sessions)
    return svc.create(case_id, payload.source_version_number)


@router.get('/pricing-cases/{case_id}/case-events')
def case_events(
    case_id: UUID,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    svc = CaseEventReadService(session)
    return {'case_id': str(case_id), 'events': svc.list_for_case(case_id)}


def source(request: Request):return OpportunityReader(request.app.state.databases.project_sessions)

@router.get('/opportunities',response_model=list[Opportunity])
def opportunities(offset: int=Query(0,ge=0),limit: int=Query(20,ge=1,le=100),stage: str|None=None,owner: str|None=None,sort: Literal['opportunity_id','name','stage']='opportunity_id',reader=Depends(source)):
    return reader.list(offset,limit,stage,owner,sort)

@router.get('/opportunities/{opportunity_id}',response_model=Opportunity)
def opportunity(opportunity_id: str,reader=Depends(source)):
    return reader.get(opportunity_id)

@router.get('/opportunities/for-pricing-cases',response_model=list[Opportunity])
def opportunities_for_pricing_cases(
    offset: int=Query(0,ge=0),
    limit: int=Query(20,ge=1,le=100),
    reader=Depends(source),
    session=Depends(price_session),
):
    """Project Track opportunities referenced by PriceTrack_Dev pricing cases only."""
    ids=[row['opportunity_id'] for row in CaseRepository(session).list(offset,limit) if row.get('opportunity_id')]
    return reader.list_by_opportunity_ids(ids)

@router.get('/pricing-cases/live-summary',response_model=list[PricingCaseLiveSummary])
def pricing_cases_live_summary(
    request: Request,
    offset: int=Query(0,ge=0),
    limit: int=Query(20,ge=1,le=100),
    principal: Principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    reader=OpportunityReader(request.app.state.databases.project_sessions)
    return LivePricingCaseService(session,reader,principal).list_summaries(offset=offset,limit=limit)

@router.post('/pricing-cases',response_model=PricingCase,status_code=201)
def create_case(payload: CreateCase,request: Request,principal: Principal=Depends(require_pricing_case_create),session=Depends(price_session),reader=Depends(source)):
    from uuid import UUID

    from price_track.db.transactions import price_transaction
    from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

    result=CaseService(session,reader).create(payload,principal)
    try:
        with price_transaction(session):
            RenewalColaSnapshotService(
                session,
                opportunity_reader=reader,
                actor_id=principal.user_id,
            ).capture_if_missing(UUID(str(result['case_id'])), notify_cp=True)
    except Exception:
        logging.getLogger('price_track.cases').warning(
            'renewal_cola_capture_skipped case_id=%s', result.get('case_id'),
        )
    logging.getLogger('price_track.cases').info('case_created request_id=%s',getattr(request.state,'request_id',''))
    return result

@router.get('/pricing-cases',response_model=list[PricingCase])
def cases(offset: int=Query(0,ge=0),limit: int=Query(20,ge=1,le=100),session=Depends(price_session)):
    return CaseRepository(session).list(offset,limit)

@router.get('/pricing-cases/dashboard-context',response_model=list[CaseDashboardContext])
def pricing_cases_dashboard_context(
    offset: int=Query(0,ge=0),
    limit: int=Query(20,ge=1,le=100),
    principal: Principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    return CaseDashboardService(session,principal).list_context(offset=offset,limit=limit)

@router.get('/pricing-cases/by-opportunity/{opportunity_id}',response_model=PricingCase)
def by_opportunity(opportunity_id: str,session=Depends(price_session)):
    row=CaseRepository(session).by_opportunity(opportunity_id)
    if not row:raise HTTPException(404,'Pricing Case not found')
    return row

@router.get('/pricing-cases/{case_id}',response_model=PricingCase)
def case(case_id: UUID,session=Depends(price_session)):
    row=CaseRepository(session).get(case_id)
    if not row:raise HTTPException(404,'Pricing Case not found')
    return row

@router.get('/pricing-cases/{case_id}/approved-quotes')
def approved_quotes(
    case_id: UUID,
    principal: Principal = Depends(authenticated_principal),
    session=Depends(price_session),
):
    try:
        with price_transaction(session):
            ResourceService(session, principal).scope(case_id)
            return ApprovedQuoteReadService(session).quotes_for_case(case_id)
    except SQLAlchemyError:
        raise HTTPException(503, 'Approved quote read unavailable') from None
