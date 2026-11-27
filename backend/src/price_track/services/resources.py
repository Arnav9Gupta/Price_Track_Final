from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from price_track.db.transactions import price_transaction
from price_track.repositories.resources import ResourceRepository, COLUMNS

class ResourceService:
    def __init__(self,session,principal,repository=None):
        self.session=session; self.principal=principal
        self.repo=repository if repository is not None else ResourceRepository(session)
    def scope(self,case_id,write=False):
        draft=self.repo.draft(case_id,write)
        if not draft:raise HTTPException(404,'Working Draft not found')
        # Conservative interim boundary: only the case creator. Wider scope policy is unresolved.
        if str(draft['created_by']).lower()!=str(self.principal.user_id).lower():
            raise HTTPException(403,'Case access is not authorized')
        if write and draft['draft_status']!='Editable':raise HTTPException(409,'Working Draft is not editable')
        return draft['draft_id']
    def list(self,case_id,side=None):return self.repo.list(self.scope(case_id),side)
    def get(self,case_id,resource_id):return self.require_resource(self.scope(case_id),resource_id)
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
            return result
        except IntegrityError:
            raise HTTPException(409,'Resource operation conflicts with related records') from None
        except SQLAlchemyError:
            raise HTTPException(503,'Resource database operation unavailable') from None
