"""HTTP regression: approval router static vs dynamic path matching."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from price_track.api.v1.approvals import service as approval_service_dep
from price_track.main import create_app
from price_track.security.dependencies import Principal, authenticated_principal
from tests.unit.test_app_startup import _mock_databases


@pytest.fixture
def client(settings):
    app = create_app(settings=settings, databases=_mock_databases())
    case_id = uuid4()
    principal = Principal(uuid4(), frozenset(), email='test@example.invalid')

    mock = MagicMock()
    mock.submit_preview.return_value = {'ready': False, 'blockers': ['offline']}
    mock.detail.return_value = {'request': {'approval_request_id': str(uuid4())}, 'steps': [], 'decisions': []}
    mock.detail_for_version.return_value = {
        'version_number': 1,
        'approval_request_id': None,
        'request': None,
        'steps': [],
        'decisions': [],
        'actionable': False,
    }

    app.dependency_overrides[authenticated_principal] = lambda: principal
    app.dependency_overrides[approval_service_dep] = lambda: mock

    with TestClient(app) as test_client:
        yield test_client, case_id, mock


def test_submit_preview_reaches_preview_handler(client):
    test_client, case_id, mock = client
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/submit-preview')
    assert resp.status_code == 200, resp.text
    mock.submit_preview.assert_called_once()
    mock.detail.assert_not_called()
    assert 'blockers' in resp.json() or resp.json().get('ready') is not None


def test_submit_preview_not_parsed_as_request_id(client):
    test_client, case_id, mock = client
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/submit-preview')
    detail = resp.json().get('detail') if resp.status_code != 200 else None
    if isinstance(detail, list):
        pytest.fail(f'submit-preview hit UUID path param validation: {detail}')
    assert resp.status_code == 200


def test_approval_detail_valid_uuid(client):
    test_client, case_id, mock = client
    request_id = uuid4()
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/{request_id}')
    assert resp.status_code == 200
    mock.detail.assert_called()
    mock.submit_preview.assert_not_called()


def test_approval_detail_rejects_non_uuid_literal(client):
    test_client, case_id, _mock = client
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/not-a-valid-uuid')
    assert resp.status_code in {404, 422}
    body = resp.json()
    if resp.status_code == 422:
        assert body['detail'][0]['loc'][-1] == 'request_id'


def test_version_specific_approval_detail(client):
    test_client, case_id, mock = client
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/versions/1')
    assert resp.status_code == 200
    mock.detail_for_version.assert_called_once()
    assert resp.json()['version_number'] == 1


def test_submit_preview_is_read_only(client):
    test_client, case_id, mock = client
    mock.submit_preview.reset_mock()
    test_client.get(f'/pricing-cases/{case_id}/approvals/submit-preview')
    mock.submit.assert_not_called()
    assert getattr(mock, 'decide', MagicMock()).call_count == 0


def test_submit_preview_sqlalchemy_returns_503_not_uuid_validation(client):
    from sqlalchemy.exc import ProgrammingError

    test_client, case_id, mock = client
    mock.submit_preview.side_effect = ProgrammingError('SELECT', {}, Exception('207 invalid column'))
    resp = test_client.get(f'/pricing-cases/{case_id}/approvals/submit-preview')
    assert resp.status_code == 503
    assert resp.json()['detail'] == 'Approval database unavailable'