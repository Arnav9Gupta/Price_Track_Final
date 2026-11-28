"""Step 6G approval read model and fail-closed write prerequisites."""
from uuid import UUID

from fastapi import HTTPException

from price_track.db.transactions import price_transaction
from price_track.repositories.approvals import ApprovalReadRepository, UnverifiedApprovalWriteRepository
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


class ApprovalService:
    def __init__(self, session, principal, write_repo=None):
        self.session, self.principal = session, principal
        self.scope = ResourceService(session, principal)
        self.scenarios = ScenarioRepository(session)
        self.governance = GovernanceRepository(session)
        self.read = ApprovalReadRepository(session)
        self.write = write_repo or UnverifiedApprovalWriteRepository()

    def _scope(self, case_id):
        return self.scope.scope(case_id)

    def _readiness(self, case_id):
        draft_id = self._scope(case_id)
        state = self.scenarios.current_state(draft_id)
        revision = current_revision(state)
        draft = state['draft']
        version = self.read.latest_version_for_draft(case_id, draft_id)
        result = None
        if version and version.get('version_id'):
            result = self.read.financial_result(version['version_id'])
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
        )
        blockers = assess_submission_blockers(ctx)
        return {
            'case_id': ctx.case_id,
            'draft_id': ctx.draft_id,
            'current_revision': ctx.current_revision,
            'version_id': ctx.version_id,
            'ready': False,  # Writes stay blocked until persistence contracts are verified.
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

    def pending(self, case_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return self.read.pending_for_actor(case_id, self.principal.user_id)

    def blocked_action(self, case_id, action, request_id: UUID | None = None,
                       comments: str | None = None):
        readiness = self.readiness(case_id)
        blockers = list(readiness['blockers'])
        if action in ('approve', 'reject', 'request_changes'):
            if request_id is None:
                raise HTTPException(422, 'Approval request identifier is required')
            detail = self.detail(case_id, request_id)
            blockers = assess_decision_blockers(
                action=action,
                request=detail['request'],
                steps=detail['steps'],
                actor_id=self.principal.user_id,
                decision_payload_comments=comments,
            )
        elif action in ('submit', 'resubmit'):
            blockers = list(readiness['blockers']) + list(WRITE_CONTRACT_BLOCKERS)
        raise HTTPException(409, blocked_write_payload(
            action,
            case_id=case_id,
            version_id=readiness.get('version_id'),
            blockers=blockers,
            request_id=request_id,
        ))