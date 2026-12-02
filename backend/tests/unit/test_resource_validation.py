from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4
from decimal import Decimal
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from price_track.schemas.resources import ResourceCreate, ResourcePatch, ResourceResponse
from price_track.services.resources import ResourceService

PAYLOAD=dict(
    delivery_side='Onshore',
    category_snapshot='Analytics',
    role_ref='Analyst',
    experience_snapshot='3-5 yrs',
    people='1.25',
    months='3.5',
    billability_pct='0.75',
    unused_capacity_covered=True,
)

@pytest.mark.parametrize('side',['Onshore','Offshore'])
def test_valid_sides(side):
    obj=ResourceCreate(**(PAYLOAD|dict(delivery_side=side)))
    row=ResourceResponse(**obj.model_dump(),draft_resource_id=uuid4(),draft_id=uuid4())
    assert row.unused_capacity_pct==Decimal('25')

@pytest.mark.parametrize('change',[dict(people=0),dict(months=-1),dict(people='1.001'),dict(billability_pct=2),dict(effective_cost_rate=-1),dict(effective_price_rate='1.1234567'),dict(delivery_side='Other'),dict(unused_capacity_covered='yes'),dict(original_cost_rate=45)])
def test_invalid_fields(change):
    with pytest.raises(ValidationError):ResourceCreate(**(PAYLOAD|change))

def test_null_and_patch_identity():
    with pytest.raises(ValidationError):ResourcePatch(people=None)
    with pytest.raises(ValidationError):ResourcePatch(draft_id=uuid4())
    assert ResourcePatch(effective_price_rate=None).model_dump(exclude_unset=True)=={'effective_price_rate':None}

class Session:
    @contextmanager
    def begin(self):yield

class Repo:
    def __init__(self,owner,status='Editable'):
        self.owner=owner;self.status=status;self.rows={};self.draft_id=uuid4()
    def draft(self,*args):return dict(draft_id=self.draft_id,draft_status=self.status,created_by=self.owner)
    def list(self,draft,side):return [v for v in self.rows.values() if not side or v['delivery_side']==side]
    def get(self,draft,id):return self.rows.get(str(id))
    def insert(self,row):self.rows[row['draft_resource_id']]=row
    def update(self,draft,id,changes):self.rows[str(id)].update(changes)
    def delete(self,draft,id):del self.rows[str(id)]
    def touch(self,*args):pass

@patch('price_track.security.financial_guard.FinancialGuard.can_view_costs', return_value=True)
def test_resource_crud_and_identity(_mock_fin):
    owner=uuid4();repo=Repo(owner);svc=ResourceService(Session(),SimpleNamespace(user_id=owner,email='est@example.com'),repo)
    row=svc.mutate(uuid4(),'create',payload=ResourceCreate(**PAYLOAD))
    id=row['draft_resource_id']
    assert len(svc.list(uuid4(),'Offshore'))==0
    row=svc.mutate(uuid4(),'update',id,ResourcePatch(people=2,months=6,effective_cost_rate=30,effective_price_rate=60,billability_pct='.5'))
    assert row['draft_resource_id']==id and row['people']==2 and row['original_cost_rate'] is None
    svc.mutate(uuid4(),'delete',id)
    with pytest.raises(HTTPException) as exc:svc.get(uuid4(),id)
    assert exc.value.status_code==404

@pytest.mark.parametrize('status,other,code',[('Locked',False,409),('Editable',True,403)])
def test_locked_and_wrong_owner(status,other,code):
    owner=uuid4();repo=Repo(owner,status);svc=ResourceService(Session(),SimpleNamespace(user_id=uuid4() if other else owner),repo)
    with pytest.raises(HTTPException) as exc:svc.mutate(uuid4(),'create',payload=ResourceCreate(**PAYLOAD))
    assert exc.value.status_code==code and not repo.rows
