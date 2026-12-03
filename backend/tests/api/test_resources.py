from uuid import uuid4
from types import SimpleNamespace
from fastapi.testclient import TestClient
from price_track.main import create_app
from price_track.security.dependencies import authenticated_principal
from price_track.db.dependencies import price_session
from price_track.api.v1.resources import service
from price_track.services.resources import ResourceService
from contextlib import contextmanager
from copy import deepcopy
from unittest.mock import MagicMock, patch

class Session:
    def __init__(self):self.rows={};self.fail=False
    @contextmanager
    def begin(self):
        old=deepcopy(self.rows)
        try:yield
        except Exception:self.rows=old;raise

class Repo:
    def __init__(self,session,owner):self.session=session;self.owner=owner;self.status='Editable';self.missing=False
    def draft(self,case,write=False):return None if self.missing else dict(draft_id='63cbb2f9-14df-4f91-9e92-03b23755801c',created_by=self.owner,draft_status=self.status)
    def list(self,draft,side):return [r for r in self.session.rows.values() if side is None or r['delivery_side']==side]
    def get(self,draft,id):return self.session.rows.get(str(id))
    def insert(self,row):self.session.rows[row['draft_resource_id']]=row
    def update(self,draft,id,changes):self.session.rows[str(id)].update(changes)
    def delete(self,draft,id):del self.session.rows[str(id)]
    def touch(self,draft):
        if self.session.fail:raise RuntimeError('simulated failure')

BODY=dict(
    delivery_side='Offshore',
    category_snapshot='AIML',
    role_ref='Analyst',
    experience_snapshot='0-2 yrs',
    people=2,
    months=3,
    billability_pct=.75,
    unused_capacity_covered=False,
)

def test_api_resource_flow(settings):
    actor=SimpleNamespace(user_id=uuid4(), email='resource-test@example.com');session=Session();repo=Repo(session,actor.user_id)
    app=create_app(settings,databases=SimpleNamespace())
    app.dependency_overrides[price_session]=lambda:session
    svc=lambda:ResourceService(session,actor,repo)
    # The service dependency includes authentication; override only the principal for API security checks.
    app.dependency_overrides[authenticated_principal]=lambda:actor
    import price_track.services.resources as module
    original=module.ResourceRepository
    module.ResourceRepository=lambda _:repo
    guard = MagicMock()
    guard.can_view_costs.return_value = True
    guard.apply_resource_rows.side_effect = lambda rows: rows
    try:
        with patch('price_track.security.financial_guard.FinancialGuard', return_value=guard):
            with TestClient(app) as client:
                url=f'/pricing-cases/{uuid4()}/draft/resources'
                response=client.post(url,json=BODY);assert response.status_code==201,response.text
                id=response.json()['draft_resource_id'];assert response.json()['unused_capacity_pct']=='25.00'
                assert client.get(url).status_code==200
                assert client.get(url+'?delivery_side=Onshore').json()==[]
                assert client.get(url+'/'+id).status_code==200
                assert client.patch(url+'/'+id,json={'people':3,'effective_cost_rate':20,'effective_price_rate':40}).status_code==200
                assert client.patch(url+'/'+id,json={'people':0}).status_code==422
                repo.status='Locked'
                assert client.delete(url+'/'+id).status_code==409
                repo.status='Editable';repo.owner=uuid4()
                assert client.post(url,json=BODY).status_code==403
                repo.owner=actor.user_id
                assert client.delete(url+'/'+id).status_code==204
                assert client.delete(url+'/'+id).status_code==404
                repo.missing=True
                assert client.post(url,json=BODY).status_code==404
                app.dependency_overrides.pop(authenticated_principal)
                assert client.get(url).status_code==401
    finally:module.ResourceRepository=original

def test_failure_rolls_back_resource():
    import pytest
    actor=SimpleNamespace(user_id=uuid4(), email='resource-test@example.com');session=Session();repo=Repo(session,actor.user_id)
    svc=ResourceService(session,actor,repo)
    from price_track.schemas.resources import ResourceCreate
    session.fail=True
    with pytest.raises(RuntimeError):svc.mutate(uuid4(),'create',payload=ResourceCreate(**BODY))
    assert not session.rows
