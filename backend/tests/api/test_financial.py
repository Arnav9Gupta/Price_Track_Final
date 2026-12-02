from types import SimpleNamespace
from uuid import uuid4
from fastapi.testclient import TestClient
from price_track.main import create_app

def test_financial_requires_auth(settings):
    app=create_app(settings,databases=SimpleNamespace())
    with TestClient(app) as client:
        assert client.get(f'/pricing-cases/{uuid4()}/draft/financial-summary').status_code==401
        paths = client.get('/openapi.json').json()['paths']
        assert '/pricing-cases/{case_id}/draft/financial-summary' in paths
        assert '/pricing-cases/{case_id}/draft/financial-calculate' in paths
