"""Reopen a Locked Working Draft for authorized revision (historical pricing versions unchanged)."""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.transactions import price_transaction
from price_track.repositories.approvals import ApprovalReadRepository
from price_track.repositories.cases import CaseRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.case_access import CaseAccessContext, CaseAccessService
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision

REOPEN_ALLOWED_CASE_STATUSES = frozenset(
    {
        'Draft',
        'Requested',
        'In Progress',
        'Rework Required',
        'Revision Requested',
    },
)

REOPEN_DENIED_CASE_STATUSES = frozenset({'Approved', 'Agreed'})


def _approval_blocks_reopen(case_status: str, latest_request_status: str | None) -> bool:
    if case_status in {'Rework Required', 'Revision Requested'}:
        return False
    if latest_request_status == 'ChangesRequested':
        return False
    return latest_request_status == 'Pending'


class WorkingDraftReviseService:
    def __init__(self, session, principal, repository=None, scope_service=None, approvals=None, cases=None):
        self.session = session
        self.principal = principal
        self.repo = repository or ScenarioRepository(session)
        self.scope = scope_service or ResourceService(session, principal)
        self.approvals = approvals or ApprovalReadRepository(session)
        self.cases = cases or CaseRepository(session)
        self.case_access = self.scope.case_access

    def _context(self, case_id, draft_row) -> CaseAccessContext:
        return CaseAccessContext(
            case_id=UUID(str(case_id)),
            created_by=UUID(str(draft_row['created_by'])),
            draft_id=UUID(str(draft_row['draft_id'])),
            draft_status=draft_row['draft_status'],
        )

    def reopen_policy(self, case_id, draft_row) -> tuple[bool, str | None]:
        ctx = self._context(case_id, draft_row)
        if draft_row['draft_status'] == 'Editable':
            return False, None
        if draft_row['draft_status'] != 'Locked':
            return False, f'Working Draft is {draft_row["draft_status"]} — save is not permitted'
        case_row = self.cases.get(case_id)
        if case_row is None:
            return False, 'Pricing Case not found'
        case_status = str(case_row.get('case_status') or '')
        if case_status in {'Rework Required', 'Revision Requested'}:
            return (
                False,
                'Returned pricing requires explicit revised draft creation — confirm Create editable draft',
            )
        if not self.case_access.can_reopen_locked_draft(ctx):
            return False, 'Case write requires the case creator or an explicit Tech COE case assignment'
        if case_status in REOPEN_DENIED_CASE_STATUSES:
            return False, 'Approved pricing is read-only — a revised draft cannot be opened without rework authorization'
        if case_status not in REOPEN_ALLOWED_CASE_STATUSES:
            return False, f'Case status {case_status} does not permit reopening the Working Draft'
        latest = self.approvals.latest_request_status(case_id)
        if _approval_blocks_reopen(case_status, latest):
            return False, 'An approval request is still pending — reopening the Working Draft is not permitted'
        return True, None

    def _revision_payload(self, case_id, draft_id, draft_row, *, revised: bool):
        ctx = self._context(case_id, draft_row)
        editable_ctx = replace(ctx, draft_status='Editable')
        state = self.repo.current_state(draft_id)
        return {
            'draft_id': str(draft_id),
            'current_revision': current_revision(state),
            'draft_status': draft_row['draft_status'],
            'resources_writable': self.case_access.can_write_resources(editable_ctx),
            'effective_rates_writable': self.case_access.can_write_effective_rates(editable_ctx),
            'revised': revised,
            'reopen_permitted': True,
            'reopen_block_reason': None,
        }

    def reopen(self, case_id):
        try:
            with price_transaction(self.session):
                draft_row = self.scope.repo.draft(case_id, write=False)
                if not draft_row:
                    raise HTTPException(404, 'Working Draft not found')
                permitted, reason = self.reopen_policy(case_id, draft_row)
                ctx = self._context(case_id, draft_row)
                self.case_access.authorize(ctx, write=False)
                draft_id = draft_row['draft_id']
                if draft_row['draft_status'] == 'Editable':
                    return self._revision_payload(case_id, draft_id, draft_row, revised=False)
                if not permitted:
                    raise HTTPException(409, reason or 'Working Draft cannot be reopened')
                self.repo.lock_draft(draft_id)
                reopened = self.repo.reopen_locked_draft(case_id, draft_id)
                if not reopened:
                    raise HTTPException(409, 'Working Draft is no longer locked')
                draft_row = dict(draft_row)
                draft_row['draft_status'] = 'Editable'
                reader = getattr(self, 'opportunity_reader', None)
                if reader is not None and hasattr(self.session, 'execute'):
                    from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

                    RenewalColaSnapshotService(
                        self.session,
                        opportunity_reader=reader,
                        actor_id=self.principal.user_id,
                    ).capture_if_missing(case_id, notify_cp=True)
                return self._revision_payload(case_id, draft_id, draft_row, revised=True)
        except SQLAlchemyError:
            raise HTTPException(503, 'Working Draft reopen is unavailable') from None

    def enrich_revision(self, case_id, draft_row, payload: dict) -> dict:
        permitted, reason = self.reopen_policy(case_id, draft_row)
        payload['reopen_permitted'] = permitted if draft_row['draft_status'] == 'Locked' else False
        payload['reopen_block_reason'] = reason if draft_row['draft_status'] == 'Locked' else None
        return payload