"""Explicit Save Draft; save metadata is excluded from Step 6F's revision."""
import logging
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from price_track.config import get_settings
from price_track.db.transactions import price_transaction
from price_track.repositories.cases import CaseRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.diagnostics.approval_sql import development_503_detail, log_sqlalchemy_failure, workspace_sql_phase
from price_track.services.base_scenario_capture import try_capture_base_scenario
from price_track.services.case_access import CaseAccessContext
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision
from price_track.services.working_draft_revise import WorkingDraftReviseService
from price_track.services.draft_saved_calculation import DraftSavedCalculationService
from price_track.services.working_draft_active_version import draft_workspace_identity
from price_track.schemas.drafts import SavedCalculationResult

_log = logging.getLogger('price_track.draft_save')


def _safe_draft_workspace_identity(session, case_id, *, draft_status: str | None) -> dict:
    try:
        return draft_workspace_identity(session, UUID(str(case_id)), draft_status=draft_status)
    except Exception:
        return {
            'logical_working_version_number': None,
            'latest_captured_version_number': None,
            'latest_captured_version_status': None,
        }


def _workspace_sql_503(
    exc: SQLAlchemyError,
    *,
    operation: str,
    case_id,
    session,
    request_id=None,
    user_message: str,
) -> None:
    log_sqlalchemy_failure(
        _log,
        operation=operation,
        case_id=case_id,
        session=session,
        exc=exc,
        request_id=request_id,
    )
    if get_settings().app_env == 'development':
        raise HTTPException(
            status_code=503,
            detail=development_503_detail(
                exc,
                operation=operation,
                request_id=request_id,
                case_id=case_id,
                session=session,
                user_message=user_message,
            ),
        ) from exc
    raise HTTPException(status_code=503, detail=user_message) from exc


class DraftSaveService:
    def __init__(self,session,principal,repository=None,scope_service=None):
        self.session=session
        self.principal=principal
        self.repo=repository or ScenarioRepository(session)
        self.scope=scope_service or ResourceService(session,principal)
        self.opportunity_reader = None

    def revision(self,case_id,*,request_id=None):
        try:
            with price_transaction(self.session):
                with workspace_sql_phase(_log, 'draft_scope_load', case_id, self.session):
                    draft_row=self.scope.repo.draft(case_id)
                    if not draft_row:
                        raise HTTPException(404,'Working Draft not found')
                    ctx=CaseAccessContext(
                        case_id=UUID(str(case_id)),
                        created_by=UUID(str(draft_row['created_by'])),
                        draft_id=UUID(str(draft_row['draft_id'])),
                        draft_status=draft_row['draft_status'],
                    )
                    self.scope.case_access.authorize(ctx,write=False)
                if self.opportunity_reader is not None:
                    from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

                    with workspace_sql_phase(_log, 'renewal_cola_capture', case_id, self.session):
                        RenewalColaSnapshotService(
                            self.session,
                            opportunity_reader=self.opportunity_reader,
                            actor_id=self.principal.user_id,
                        ).capture_eligible_if_missing(case_id)
                draft_id=draft_row['draft_id']
                with workspace_sql_phase(_log, 'current_state', case_id, self.session):
                    state = self.repo.current_state(draft_id, for_update=False)
                    payload = {
                    'draft_id': str(draft_id),
                    'current_revision': current_revision(state),
                    'draft_status': draft_row['draft_status'],
                    'resources_writable': self.scope.case_access.can_write_resources(ctx),
                    'effective_rates_writable': self.scope.case_access.can_write_effective_rates(ctx),
                    'draft_saved_at': state['draft'].get('saved_at'),
                    'saved_revision': state['draft'].get('saved_revision'),
                    'bench_loading_pct': state['draft'].get('bench_loading_pct'),
                    'hours_per_month': state['draft'].get('hours_per_month'),
                }
                with workspace_sql_phase(_log, 'saved_calculation_resolve', case_id, self.session):
                    saved_calc = DraftSavedCalculationService(
                        self.session, self.opportunity_reader,
                    ).resolve(
                        case_id,
                        UUID(str(draft_id)),
                        saved_revision=state['draft'].get('saved_revision'),
                        saved_at=state['draft'].get('saved_at'),
                    )
                    payload['saved_calculation'] = SavedCalculationResult.model_validate(saved_calc)
                with workspace_sql_phase(_log, 'revision_enrich', case_id, self.session):
                    enriched = WorkingDraftReviseService(
                        self.session, self.principal, self.repo, self.scope,
                    ).enrich_revision(case_id, draft_row, payload)
                    enriched.update(
                        _safe_draft_workspace_identity(
                            self.session,
                            case_id,
                            draft_status=str(draft_row.get('draft_status') or ''),
                        ),
                    )
                    return enriched
        except SQLAlchemyError as exc:
            _workspace_sql_503(
                exc,
                operation='draft_revision',
                case_id=case_id,
                session=self.session,
                request_id=request_id,
                user_message='Working Draft revision is unavailable',
            )

    def save(self,case_id,expected_revision,*,request_id=None,bench_loading_pct=None):
        if not isinstance(expected_revision,str) or len(expected_revision)!=64:
            raise HTTPException(422,'A valid expected draft revision is required')
        try:
            with price_transaction(self.session):
                draft_id=self.scope.scope(case_id,write=True)
                if not self.repo.draft_save_contract():
                    raise HTTPException(409,'Deployed Save Draft columns are not verified')
                state=self.repo.current_state(draft_id)
                revision_before=current_revision(state)
                if revision_before!=expected_revision:
                    raise HTTPException(409,'Working Draft changed before Save Draft')
                if bench_loading_pct is not None and hasattr(self.repo, 'apply_draft_assumptions'):
                    from decimal import Decimal

                    assumptions = {
                        'hours_per_month': state['draft'].get('hours_per_month'),
                        'bench_loading_pct': Decimal(str(bench_loading_pct)),
                        'discount_pct': state['draft'].get('discount_pct'),
                        'currency_code': state['draft'].get('currency_code'),
                        'calculation_revision': state['draft'].get('calculation_revision'),
                    }
                    self.repo.apply_draft_assumptions(draft_id, assumptions)
                else:
                    if bench_loading_pct is not None and not hasattr(self.repo, 'apply_draft_assumptions'):
                        raise HTTPException(
                            409,
                            'Bench loading cannot be saved — draft assumptions contract is unavailable',
                        )
                state=self.repo.current_state(draft_id)
                revision=current_revision(state)
                saved=self.repo.save_draft(case_id,draft_id,self.principal.user_id,revision)
                if not saved:
                    raise HTTPException(409,'Working Draft is no longer editable')
                if self.opportunity_reader is not None:
                    from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

                    RenewalColaSnapshotService(
                        self.session,
                        opportunity_reader=self.opportunity_reader,
                        actor_id=self.principal.user_id,
                    ).capture_eligible_if_missing(case_id)
                state=self.repo.current_state(draft_id)
                try:
                    case_row=CaseRepository(self.session).get(case_id)
                except AttributeError:
                    case_row=None
                base_captured=(
                    try_capture_base_scenario(
                        self.repo,
                        case_row,
                        case_id,
                        draft_id,
                        state,
                        revision,
                        self.principal.user_id,
                        session=self.session,
                        opportunity_reader=self.opportunity_reader,
                    )
                    if case_row is not None
                    else False
                )
                state['draft']['saved_at'] = saved['saved_at']
                state['draft']['saved_revision'] = revision
                from price_track.services.case_event_write import record_case_event

                record_case_event(
                    self.session,
                    case_id=case_id,
                    actor_user_id=UUID(str(self.principal.user_id)),
                    event_type='DraftSaved',
                    details={'draft_id': str(draft_id), 'saved_revision': revision},
                    occurred_at=saved['saved_at'],
                )
                try:
                    captured = DraftSavedCalculationService(self.session, self.opportunity_reader).capture_on_save(
                        case_id,
                        UUID(str(draft_id)),
                        state,
                        saved_revision=revision,
                        saved_at=saved['saved_at'],
                        actor_id=UUID(str(self.principal.user_id)),
                    )
                    if not captured:
                        _log.warning(
                            'DraftRevisionSaved capture skipped case_id=%s draft_id=%s',
                            case_id,
                            draft_id,
                        )
                except Exception:
                    _log.exception(
                        'DraftRevisionSaved capture failed case_id=%s draft_id=%s',
                        case_id,
                        draft_id,
                    )
                saved_calc = DraftSavedCalculationService(
                    self.session, self.opportunity_reader,
                ).resolve(
                    case_id,
                    UUID(str(draft_id)),
                    saved_revision=revision,
                    saved_at=saved['saved_at'],
                )
                try:
                    from price_track.security.financial_guard import FinancialGuard

                    guard = FinancialGuard(self.session, self.principal)
                    if saved_calc.get('financial_preview') and not guard.can_view_costs():
                        saved_calc['financial_preview'] = guard.redact_financial_preview(
                            saved_calc['financial_preview'],
                        )
                except Exception:
                    pass
                result = {
                    'draft_id': str(draft_id),
                    'saved_revision': revision,
                    'saved_at': saved['saved_at'],
                    'saved_by': str(saved['saved_by']),
                    'base_scenario_captured': base_captured,
                    'saved_calculation': SavedCalculationResult.model_validate(saved_calc),
                }
                result.update(
                    _safe_draft_workspace_identity(
                        self.session,
                        case_id,
                        draft_status=str(state['draft'].get('draft_status') or ''),
                    ),
                )
                return result
        except SQLAlchemyError as exc:
            _workspace_sql_503(
                exc,
                operation='draft_save',
                case_id=case_id,
                session=self.session,
                request_id=request_id,
                user_message='Save Draft database operation failed',
            )