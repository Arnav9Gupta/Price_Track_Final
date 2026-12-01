from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from price_track.db.transactions import price_transaction
from price_track.repositories.resources import ResourceRepository, COLUMNS
from price_track.services.case_access import CaseAccessContext, CaseAccessService


def _canonical_delivery_side(value) -> str:
    text = str(value or '').strip().lower()
    if text == 'onshore':
        return 'Onshore'
    if text == 'offshore':
        return 'Offshore'
    return str(value or '').strip()


class ResourceService:
    def __init__(self,session,principal,repository=None,case_access=None):
        self.session=session; self.principal=principal
        self.repo=repository if repository is not None else ResourceRepository(session)
        self.case_access=case_access or CaseAccessService(session,principal)
    def scope(self,case_id,write=False):
        draft=self.repo.draft(case_id,write)
        if not draft:raise HTTPException(404,'Working Draft not found')
        self.case_access.authorize(
            CaseAccessContext(
                case_id=UUID(str(case_id)),
                created_by=UUID(str(draft['created_by'])),
                draft_id=UUID(str(draft['draft_id'])),
                draft_status=draft['draft_status'],
            ),
            write=write,
        )
        return draft['draft_id']
    def list(self, case_id, side=None):
        from price_track.security.financial_guard import FinancialGuard

        rows = self.repo.list(self.scope(case_id), side)
        out = [{**dict(row), 'delivery_side': _canonical_delivery_side(row['delivery_side'])} for row in rows]
        return FinancialGuard(self.session, self.principal).apply_resource_rows(out)

    def get(self, case_id, resource_id):
        from price_track.security.financial_guard import FinancialGuard

        row = dict(self.require_resource(self.scope(case_id), resource_id))
        guarded = FinancialGuard(self.session, self.principal).apply_resource_rows([row])
        return guarded[0]
    def require_resource(self,draft,resource):
        row=self.repo.get(draft,resource)
        if row is None:raise HTTPException(404,'Resource not found in Working Draft')
        return row
    def mutate(self,case_id,operation,resource_id=None,payload=None):
        try:
            with price_transaction(self.session):
                draft=self.scope(case_id,True)
                if operation=='create':
                    row={c:None for c in COLUMNS}
                    row.update(payload.model_dump(),draft_resource_id=str(uuid4()),draft_id=str(draft))
                    self.repo.insert(row);result=row
                else:
                    old=dict(self.require_resource(draft,resource_id))
                    if operation=='update':
                        changes=payload.model_dump(exclude_unset=True)
                        self.repo.update(draft,resource_id,changes);result=old|changes
                    else:self.repo.delete(draft,resource_id);result=None
                self.repo.touch(draft)
            if result is None:
                return result
            from price_track.security.financial_guard import FinancialGuard
            return FinancialGuard(self.session, self.principal).apply_resource_rows([result])[0]
        except IntegrityError:
            raise HTTPException(409,'Resource operation conflicts with related records') from None
        except SQLAlchemyError:
            raise HTTPException(503,'Resource database operation unavailable') from None
