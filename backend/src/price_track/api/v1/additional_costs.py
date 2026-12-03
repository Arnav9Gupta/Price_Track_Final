"""Read committed Additional Cost inputs from the verified draft tables."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from pydantic import BaseModel, Field
from price_track.schemas.scenarios import ScenarioCost
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.scenarios import current_revision, cost_total
from price_track.uuid_canonical import coerce_uuid
from price_track.db.dependencies import price_session
from price_track.security.dependencies import authenticated_principal
from price_track.services.resources import ResourceService
from price_track.db.transactions import price_transaction
from price_track.security.financial_guard import FinancialGuard

router=APIRouter(tags=['additional-costs'])


class CostSave(BaseModel):
    expected_revision: str=Field(pattern=r'^[0-9a-f]{64}$')
    costs: list[ScenarioCost]=Field(max_length=4)


@router.get('/pricing-cases/{case_id}/draft/additional-costs')
def additional_costs(case_id:UUID,principal=Depends(authenticated_principal),session=Depends(price_session)):
    with price_transaction(session):
        draft_id=ResourceService(session,principal).scope(case_id)
        rows = [
            dict(row)
            for row in session.execute(
                text(
                    '''
            SELECT t.cost_type_id,t.cost_code,t.cost_item_name,t.fixed_notes,
                   c.committed_quantity AS quantity,c.committed_unit_cost AS unit_cost,
                   c.committed_months AS months,c.committed_total_cost,c.saved_by,c.saved_at
            FROM pt.additional_cost_type t
            LEFT JOIN pt.draft_additional_cost c
              ON c.cost_type_id=t.cost_type_id AND c.draft_id=:draft_id
            WHERE t.active=1 AND t.cost_code IN ('PT5B_1','PT5B_2','PT5B_3','PT5B_4')
            ORDER BY t.display_order,t.cost_type_id'''
                ),
                {'draft_id': str(draft_id)},
            ).mappings()
        ]
        guard = FinancialGuard(session, principal)
        if guard.can_view_costs():
            return rows
        return [guard.redact_additional_cost_row(row) for row in rows]


@router.put('/pricing-cases/{case_id}/draft/additional-costs')
def save_additional_costs(case_id:UUID,payload:CostSave,principal=Depends(authenticated_principal),
                          session=Depends(price_session)):
    with price_transaction(session):
        FinancialGuard(session, principal).require_view_costs_for_write()
        draft_id=ResourceService(session,principal).scope(case_id,write=True)
        repo=ScenarioRepository(session)
        state=repo.current_state(draft_id)
        if current_revision(state)!=payload.expected_revision:
            raise HTTPException(409,'Working Draft changed before Additional Costs save')
        eligible=repo.allowed_costs()
        try:
            keys=[coerce_uuid(cost.cost_type_id) for cost in payload.costs]
        except ValueError:
            raise HTTPException(422,'Duplicate or unavailable Additional Cost type') from None
        if len(set(keys))!=len(keys) or not set(keys)<=eligible:
            raise HTTPException(422,'Duplicate or unavailable Additional Cost type')
        rows=[dict(cost.model_dump(),total=cost_total(cost.model_dump())) for cost in payload.costs]
        repo.apply_costs(draft_id,state['costs'],rows,eligible,principal.user_id)
        after=repo.current_state(draft_id)
        from price_track.services.case_event_write import record_case_event

        record_case_event(
            session,
            case_id=case_id,
            actor_user_id=principal.user_id,
            event_type='AdditionalCostsSaved',
            details={'draft_id': str(draft_id), 'cost_type_ids': [str(k) for k in keys]},
        )
        return {'draft_id':str(draft_id),'current_revision':current_revision(after),
                'saved_cost_types':[str(key) for key in keys]}
