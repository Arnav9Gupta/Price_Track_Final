from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from price_track.db.transactions import price_transaction
from price_track.repositories.cases import CaseRepository
from price_track.services.case_event_write import record_case_event


class CaseService:
    def __init__(self, session, source):
        self.session = session
        self.source = source

    def create(self, payload, principal):
        opportunity=self.source.get(payload.opportunity_id)
        if not self.source.user_exists(principal.user_id):raise HTTPException(403,'Active source user required')
        proposal=opportunity['proposal_number']
        if proposal is not None and len(proposal.encode('utf-16-le'))//2>128:
            raise HTTPException(422,'Source proposal number exceeds supported length')
        if len(payload.opportunity_id.encode('utf-16-le'))//2>64:
            raise HTTPException(422,'Opportunity identifier exceeds supported length')
        repo=CaseRepository(self.session)
        now=datetime.now(timezone.utc).replace(tzinfo=None)
        case_id = uuid4()
        draft_id = uuid4()
        row = dict(
            case_id=str(case_id),
            opportunity_id=payload.opportunity_id,
            proposal_number=proposal,
            case_status='Draft',
            created_by=str(principal.user_id),
            created_at=now,
        )
        draft_row = dict(
            draft_id=str(draft_id),
            case_id=row['case_id'],
            draft_status='Editable',
            currency_code=payload.currency_code,
            hours_per_month=payload.hours_per_month,
            bench_loading_pct=payload.bench_loading_pct,
            updated_at=now,
        )
        try:
            with price_transaction(self.session):
                if repo.by_opportunity(payload.opportunity_id):
                    raise HTTPException(409, 'Pricing Case already exists')
                repo.insert_case(row)
                repo.insert_draft(draft_row)
                record_case_event(
                    self.session,
                    case_id=case_id,
                    actor_user_id=UUID(str(principal.user_id)),
                    event_type='PricingCaseCreated',
                    details={
                        'opportunity_id': payload.opportunity_id,
                        'proposal_number': proposal,
                        'logical_version_number': 1,
                    },
                    occurred_at=now,
                )
                record_case_event(
                    self.session,
                    case_id=case_id,
                    actor_user_id=UUID(str(principal.user_id)),
                    event_type='InitialWorkingDraftCreated',
                    details={
                        'draft_id': str(draft_id),
                        'draft_status': 'Editable',
                        'logical_version_number': 1,
                    },
                    occurred_at=now,
                )
        except IntegrityError:
            # Another request may have won the source-ID unique constraint race.
            if repo.by_opportunity(payload.opportunity_id):raise HTTPException(409,'Pricing Case already exists') from None
            raise HTTPException(409,'Pricing Case transaction conflicted') from None
        refreshed = repo.get(row['case_id'])
        return dict(refreshed) if refreshed else row
