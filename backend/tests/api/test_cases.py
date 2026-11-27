from uuid import uuid4
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from price_track.main import create_app
from price_track.api.v1.cases import source
from price_track.security.dependencies import authenticated_principal, Principal

class Reader:
    def list(self,*args):return [self.get('006TEST')]
    def get(self,id):return dict(opportunity_id=id,proposal_number='TEST',name='Fictional',stage='Discovery',owner_id=None)

def test_opportunity_access(settings):
    app=create_app(settings,databases=SimpleNamespace())
    app.dependency_overrides[source]=lambda:Reader()
    with TestClient(app) as client:
        assert client.get('/opportunities').status_code==401
        app.dependency_overrides[authenticated_principal]=lambda:Principal(uuid4(),frozenset())
        assert client.get('/opportunities').status_code==200
        assert client.get('/opportunities/006TEST').json()['opportunity_id']=='006TEST'
        assert client.get('/opportunities?sort=DROP').status_code==422
        assert client.get('/opportunities?limit=101').status_code==422
        assert client.get('/opportunities?offset=-1').status_code==422

from price_track.schemas.cases import CreateCase
from pydantic import ValidationError

def test_creation_requires_explicit_assumptions():
    with pytest.raises(ValidationError):CreateCase(opportunity_id='006TEST')
    with pytest.raises(ValidationError):CreateCase(opportunity_id=' x ',currency_code='USD',hours_per_month=160,bench_loading_pct=0)
