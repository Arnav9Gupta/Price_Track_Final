"""Step 6G approval read model and fail-closed write prerequisites."""
from uuid import UUID

import logging

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from price_track.config import get_settings
from price_track.db.transactions import price_transaction
from price_track.diagnostics.approval_sql import (
    development_submission_failure_detail,
    log_submission_integrity_failure,
)
from price_track.repositories.approvals import ApprovalReadRepository, UnverifiedApprovalWriteRepository
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.governance import GovernanceRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.approval_commands import (
    WRITE_CONTRACT_BLOCKERS,
    SubmissionContext,
    assess_decision_blockers,
    assess_submission_blockers,
    blocked_write_payload,
)
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision
from price_track.services.approval_decisions import ApprovalDecisionService
from price_track.services.approval_submission import ApprovalSubmissionService

_log = logging.getLogger('price_track.approvals')


class ApprovalService:
    def __init__(self, session, principal, write_repo=None, *, opportunity_reader=None):
        self.session, self.principal = session, principal
        self.scope = ResourceService(session, principal)
        self.scenarios = ScenarioRepository(session)
        self.governance = GovernanceRepository(session)
        self.read = ApprovalReadRepository(session)
        self._opportunity_reader = opportunity_reader
        self._sql_writes = ApprovalWriteRepository(session)
        self._write_override = write_repo
        self._write_resolved: UnverifiedApprovalWriteRepository | ApprovalWriteRepository | None = None

    @property
    def write(self):
        """Resolve write repository on first use (not during FastAPI dependency construction)."""
        if self._write_override is not None:
            return self._write_override
        if self._write_resolved is None:
            self._write_resolved = (
                self._sql_writes
                if self._sql_writes.contract_available()
                else UnverifiedApprovalWriteRepository()
            )
        return self._write_resolved

    def _scope(self, case_id):
        return self.scope.scope(case_id)

    def _readiness(self, case_id):
        draft_id = self._scope(case_id)
        state = self.scenarios.current_state(draft_id, for_update=False)
        revision = current_revision(state)
        draft = state['draft']
        version = self.read.latest_version_for_draft(case_id, draft_id)
        result = None
        if version and version.get('version_id'):
            result = self.read.financial_result(version['version_id'])
        promotion_blocked = not self._sql_writes.contract_available()
        latest_status = self.read.latest_request_status(case_id)
        pending_for_version = False
        if version and version.get('version_id'):
            pending_for_version = self._sql_writes.pending_request_for_version(UUID(str(version['version_id'])))
        ctx = SubmissionContext(
            case_id=str(case_id),
            draft_id=str(draft_id),
            current_revision=revision,
            version_id=str(version['version_id']) if version else None,
            version_status=version['version_status'] if version else None,
            captured_revision=version['captured_draft_revision'] if version else None,
            saved_revision=draft.get('saved_revision'),
            financial_result=dict(result) if result else None,
            effective_governance_count=len(self.governance.effective_versions()),
            provisional_promotion_blocked=promotion_blocked,
            latest_request_status=latest_status,
            pending_request_for_version=pending_for_version,
        )
        blockers = assess_submission_blockers(ctx)
        ready = not blockers and not promotion_blocked
        return {
            'case_id': ctx.case_id,
            'draft_id': ctx.draft_id,
            'current_revision': ctx.current_revision,
            'version_id': ctx.version_id,
            'ready': ready,
            'submission_persistence_verified': not promotion_blocked,
            'blockers': blockers,
        }

    def readiness(self, case_id):
        with price_transaction(self.session):
            return self._readiness(case_id)

    def history(self, case_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return self.read.history(case_id)

    def detail(self, case_id, request_id):
        with price_transaction(self.session):
            self._scope(case_id)
            data = self.read.request_detail(case_id, request_id)
            if data is None:
                raise HTTPException(404, 'Approval request not found in Pricing Case')
            return data

    def detail_for_version(self, case_id: UUID, version_number: int):
        with price_transaction(self.session):
            self._scope(case_id)
            request_id = self.read.request_id_for_version_number(case_id, version_number)
            if request_id is None:
                return {
                    'version_number': version_number,
                    'approval_request_id': None,
                    'request': None,
                    'steps': [],
                    'decisions': [],
                    'actionable': False,
                }
            data = self.read.request_detail(case_id, request_id)
            if data is None:
                raise HTTPException(404, 'Approval request not found for this pricing version')
            illustrative = str(data['request'].get('status', '')) not in ('Pending', 'Approved', 'ChangesRequested')
            if illustrative:
                data = {**data, 'actionable': False}
            data['version_number'] = version_number
            data['approval_request_id'] = str(request_id)
            version_id_raw = data['request'].get('version_id')
            if version_id_raw:
                fin = self.read.version_financial_snapshot(UUID(str(version_id_raw)))
                if fin:
                    data['version_financial'] = fin
            requested_by = data['request'].get('requested_by')
            if requested_by:
                submitter = self.read.submitter_display(UUID(str(requested_by)))
                if submitter:
                    data['submitted_by'] = submitter
            return data

    def pending(self, case_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return self.read.pending_for_actor(case_id, self.principal.user_id)

    def submit(self, case_id: UUID):
        return ApprovalSubmissionService(
            self.session,
            self.principal,
            opportunity_reader=self._opportunity_reader,
        ).submit(case_id)

    def submit_preview(self, case_id: UUID):
        with price_transaction(self.session):
            self._scope(case_id)
            return ApprovalSubmissionService(
                self.session,
                self.principal,
                opportunity_reader=self._opportunity_reader,
            ).preview(case_id)

    def decide(self, case_id: UUID, request_id: UUID, action: str, comments: str | None = None):
        return ApprovalDecisionService(self.session, self.principal).decide(
            case_id,
            request_id,
            action,
            comments,
        )

    def blocked_action(self, case_id, action, request_id: UUID | None = None,
                       comments: str | None = None):
        if action in ('submit', 'resubmit'):
            try:
                return self.submit(case_id)
            except HTTPException:
                raise
            except ValueError as exc:
                from price_track.services.snapshots import SnapshotFreezeError

                if isinstance(exc, SnapshotFreezeError):
                    _log.error(
                        'approval_snapshot_freeze_failed',
                        extra={
                            'case_id': str(case_id),
                            'type_name': exc.type_name,
                            'path': exc.path,
                            'stage': exc.stage,
                            'context': exc.context,
                        },
                        exc_info=True,
                    )
                    detail = {
                        'ready': False,
                        'phase': 'approval_persistence_validation',
                        'blockers': [str(exc)],
                    }
                    if get_settings().app_env == 'development':
                        detail['snapshot_freeze'] = {
                            'type_name': exc.type_name,
                            'path': exc.path,
                            'stage': exc.stage,
                            **exc.context,
                        }
                    raise HTTPException(409, detail) from exc
                _log.exception(
                    'approval_persistence_validation_value_error case_id=%s',
                    case_id,
                )
                raise HTTPException(
                    409,
                    {
                        'ready': False,
                        'phase': 'approval_persistence_validation',
                        'blockers': [str(exc)],
                    },
                ) from exc
            except (IntegrityError, SQLAlchemyError) as exc:
                log_submission_integrity_failure(
                    _log,
                    case_id=case_id,
                    session=self.session,
                    exc=exc,
                )
                if get_settings().app_env == 'development':
                    raise HTTPException(
                        503,
                        detail=development_submission_failure_detail(
                            exc,
                            case_id=case_id,
                            session=self.session,
                        ),
                    ) from exc
                raise HTTPException(503, 'Approval submission failed') from exc
            except Exception as exc:
                log_submission_integrity_failure(
                    _log,
                    case_id=case_id,
                    session=self.session,
                    exc=exc,
                )
                if get_settings().app_env == 'development':
                    raise HTTPException(
                        503,
                        detail=development_submission_failure_detail(
                            exc,
                            case_id=case_id,
                            session=self.session,
                        ),
                    ) from exc
                raise HTTPException(503, f'Approval submission failed: {exc}') from exc
        if action in ('approve', 'reject', 'request_changes'):
            if request_id is None:
                raise HTTPException(422, 'Approval request identifier is required')
            contract_ok = self._sql_writes.decision_contract_available()
            detail = self.detail(case_id, request_id)
            blockers = assess_decision_blockers(
                action=action,
                request=detail['request'],
                steps=detail['steps'],
                actor_id=self.principal.user_id,
                decision_payload_comments=comments,
                contract_verified=contract_ok,
            )
            if blockers:
                readiness = self.readiness(case_id)
                raise HTTPException(
                    409,
                    blocked_write_payload(
                        action,
                        case_id=case_id,
                        version_id=readiness.get('version_id'),
                        blockers=blockers,
                        request_id=request_id,
                    ),
                )
            if not contract_ok:
                readiness = self.readiness(case_id)
                raise HTTPException(
                    409,
                    blocked_write_payload(
                        action,
                        case_id=case_id,
                        version_id=readiness.get('version_id'),
                        blockers=[
                            'Persisted approval decision transaction is unverified',
                            *list(WRITE_CONTRACT_BLOCKERS[1:]),
                        ],
                        request_id=request_id,
                    ),
                )
            return self.decide(case_id, request_id, action, comments)
        readiness = self.readiness(case_id)
        raise HTTPException(
            409,
            blocked_write_payload(
                action,
                case_id=case_id,
                version_id=readiness.get('version_id'),
                blockers=list(readiness['blockers']),
                request_id=request_id,
            ),
        )