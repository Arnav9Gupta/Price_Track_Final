"""Explicit Save Draft; save metadata is excluded from Step 6F's revision."""
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from price_track.db.transactions import price_transaction
from price_track.repositories.cases import CaseRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.base_scenario_capture import try_capture_base_scenario
from price_track.services.case_access import CaseAccessContext
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision
from price_track.services.working_draft_revise import WorkingDraftReviseService


class DraftSaveService:
    def __init__(self,session,principal,repository=None,scope_service=None):
        self.session=session
        self.principal=principal
        self.repo=repository or ScenarioRepository(session)
        self.scope=scope_service or ResourceService(session,principal)

    def revision(self,case_id):
        try:
            with price_transaction(self.session):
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
                draft_id=draft_row['draft_id']
                state = self.repo.current_state(draft_id)
                payload = {
                    'draft_id': str(draft_id),
                    'current_revision': current_revision(state),
                    'draft_status': draft_row['draft_status'],
                    'resources_writable': self.scope.case_access.can_write_resources(ctx),
                    'effective_rates_writable': self.scope.case_access.can_write_effective_rates(ctx),
                    'draft_saved_at': state['draft'].get('saved_at'),
                }
                return WorkingDraftReviseService(self.session, self.principal, self.repo, self.scope).enrich_revision(
                    case_id, draft_row, payload,
                )
        except SQLAlchemyError:
            raise HTTPException(503,'Working Draft revision is unavailable') from None

    def save(self,case_id,expected_revision):
        if not isinstance(expected_revision,str) or len(expected_revision)!=64:
            raise HTTPException(422,'A valid expected draft revision is required')
        try:
            with price_transaction(self.session):
                draft_id=self.scope.scope(case_id,write=True)
                if not self.repo.draft_save_contract():
                    raise HTTPException(409,'Deployed Save Draft columns are not verified')
                state=self.repo.current_state(draft_id)
                revision=current_revision(state)
                if revision!=expected_revision:
                    raise HTTPException(409,'Working Draft changed before Save Draft')
                saved=self.repo.save_draft(case_id,draft_id,self.principal.user_id,revision)
                if not saved:
                    raise HTTPException(409,'Working Draft is no longer editable')
                state=self.repo.current_state(draft_id)
                try:
                    case_row=CaseRepository(self.session).get(case_id)
                except AttributeError:
                    case_row=None
                base_captured=(
                    try_capture_base_scenario(
                        self.repo,case_row,case_id,draft_id,state,revision,self.principal.user_id,
                    )
                    if case_row is not None
                    else False
                )
                return {
                    'draft_id': str(draft_id),
                    'saved_revision': revision,
                    'saved_at': saved['saved_at'],
                    'saved_by': str(saved['saved_by']),
                    'base_scenario_captured': base_captured,
                }
        except SQLAlchemyError:
            raise HTTPException(503,'Save Draft database operation failed') from None
