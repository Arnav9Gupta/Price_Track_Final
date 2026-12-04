"""Authenticated HTTP wiring for submit-preview (mocked SQL; not live SQL Server E2E)."""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from price_track.main import create_app
from price_track.repositories.versions import VersionRepository
from price_track.security import local_auth
from tests.unit.test_stored_password import _passlib_scrypt_mcf


@pytest.fixture(autouse=True)
def _testclient_satisfies_local_browser_guard(monkeypatch):
    """Starlette TestClient uses host testclient; Live dev browser uses loopback."""
    monkeypatch.setattr(local_auth, '_local_request', lambda _request: None)

TECH_COE_EMAIL = 'aarav.rao@example.com'
_TECH_COE_PASSWORD = 'aarav.rao-local-dev'

_INDEX_NAMES = {
    'UX_version_source_revision',
    'UX_version_resource_source',
    'CK_version_provisional_state',
    'CK_version_provisional_result_status',
    'CK_version_provisional_result_blockers',
    'CK_version_provisional_result_preview',
}
_TRIGGER_NAMES = {
    'TR_approval_request_no_provisional',
    'TR_version_status_guard',
    'TR_version_immutable_inputs',
    'TR_version_resource_immutable',
    'TR_version_cost_immutable',
    'TR_version_provisional_result_guard',
    'TR_version_final_result_no_provisional',
}


def _provisional_catalog_rows():
    required = {
        'pricing_version': (
            'captured_at',
            'captured_by',
            'source_draft_id',
            'captured_draft_revision',
            'submitted_at',
            'submitted_by',
            'governance_version_id',
        ),
        'version_resource': ('source_draft_resource_id',),
        'version_financial_result': (
            'onshore_cost',
            'offshore_cost',
            'bench_cost',
            'additional_cost',
            'total_cost',
            'total_revenue',
        ),
        'version_provisional_result': (
            'version_id',
            'financial_status',
            'blockers_json',
            'preview_json',
            'calculation_revision',
            'captured_at',
        ),
    }
    rows = []
    for table, cols in required.items():
        for col in cols:
            nullable = table == 'pricing_version' and col in (
                'submitted_at',
                'submitted_by',
                'governance_version_id',
            )
            rows.append({'table_name': table, 'column_name': col, 'is_nullable': nullable})
    return rows


class _Result:
    def __init__(self, *, scalar=None, rows=None):
        self._scalar = scalar
        self._rows = rows or []

    def scalar_one(self):
        return self._scalar

    def scalar(self):
        return self._scalar

    def mappings(self):
        return self

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)

    def scalars(self):
        class _Scalars:
            def __init__(self, items):
                self._items = items

            def __iter__(self):
                return iter(self._items)

        return _Scalars(self._rows)

    def one(self):
        if not self._rows:
            raise AssertionError('expected row')
        return self._rows[0]


class _IntegrationSession:
    def __init__(self, user_id, email: str):
        self.user_id = user_id
        self.email = email.lower()

    def execute(self, statement, params=None):
        sql = getattr(statement, 'text', str(statement))
        params = params or {}
        if 'COUNT_BIG' in sql and 'auth_users' in sql:
            match = params.get('id') == str(self.user_id) and params.get('email') == self.email
            return _Result(scalar=1 if match else 0)
        if 'FROM dbo.auth_users' in sql and 'password' not in sql:
            email = (params.get('email') or '').lower()
            if email == self.email:
                return _Result(rows=[{'id': self.user_id}])
            return _Result()
        if 'auth_password_credentials' in sql:
            return _Result(
                rows=[
                    {
                        'password_algorithm': 'scrypt',
                        'password_hash': _passlib_scrypt_mcf(_TECH_COE_PASSWORD),
                    },
                ],
            )
        if 'sys.tables' in sql and 'sys.columns' in sql:
            return _Result(rows=_provisional_catalog_rows())
        if 'FROM sys.indexes' in sql:
            return _Result(rows=list(_INDEX_NAMES))
        if 'FROM sys.triggers' in sql and 'parent_id IN' in sql:
            return _Result(rows=list(_TRIGGER_NAMES))
        if 'OBJECT_ID' in sql:
            return _Result(scalar=12345)
        if 'OBJECT_DEFINITION' in sql:
            return _Result(
                scalar="PTSUBMIT N'Submitted' Provisional TR_version_status_guard",
            )
        if 'FROM pt.working_draft' in sql or 'working_draft' in sql.lower():
            return _Result()
        if 'COL_LENGTH' in sql:
            return _Result(scalar=32)
        return _Result()

    def scalar(self, sql, params=None):
        text = getattr(sql, 'text', str(sql))
        if 'DB_NAME()' in text:
            return 'PriceTrack_Dev'
        if 'OBJECT_ID' in text:
            return 12345
        return 1

    @contextmanager
    def begin(self):
        yield self


class _Sessions:
    def __init__(self, session):
        self._session = session

    def __call__(self):
        return self

    def __enter__(self):
        return self._session

    def __exit__(self, *exc):
        return False


@pytest.fixture
def dev_integration_settings(settings):
    return settings.model_copy(
        update={
            'app_env': 'development',
            'dev_multi_account_auth_enabled': True,
            'dev_auth_enabled': False,
            'dev_session_signing_key': SecretStr('x' * 32),
            'price_track_database': 'PriceTrack_Dev',
        },
    )


@pytest.fixture
def authenticated_app(dev_integration_settings):
    user_id = uuid4()
    session = _IntegrationSession(user_id, TECH_COE_EMAIL)
    databases = SimpleNamespace(
        price_sessions=_Sessions(session),
        project_sessions=_Sessions(session),
        dispose=lambda: None,
    )
    return create_app(settings=dev_integration_settings, databases=databases), user_id


def test_dev_login_tech_coe_session(authenticated_app):
    """Real session cookie + authenticated_principal COUNT query (mocked DB)."""
    app, _user_id = authenticated_app
    with TestClient(app, base_url='http://localhost') as client:
        login = client.post(
            '/auth/login',
            json={'email': TECH_COE_EMAIL, 'password': _TECH_COE_PASSWORD},
            headers={'Origin': 'http://localhost'},
        )
        assert login.status_code == 200, login.text
        assert client.cookies.get('pt_dev_session')


def test_authenticated_submit_preview_route_not_internal_error(authenticated_app, monkeypatch):
    """Mocked SQL — verifies auth + ApprovalService construction + handler entry (not live SSMS)."""
    monkeypatch.setenv('PT_DEBUG_TRACE', '1')
    app, _user_id = authenticated_app
    with TestClient(app, base_url='http://localhost') as client:
        login = client.post(
            '/auth/login',
            json={'email': TECH_COE_EMAIL, 'password': _TECH_COE_PASSWORD},
            headers={'Origin': 'http://localhost'},
        )
        assert login.status_code == 200, login.text
        case_id = uuid4()
        preview = client.get(
            f'/pricing-cases/{case_id}/approvals/submit-preview',
            headers={'X-Request-ID': 'integration-test-req'},
        )
        assert preview.status_code != 500, preview.text
        assert preview.json().get('detail') != 'Internal server error'
        assert 'X-Request-ID' in preview.headers


def test_submit_preview_unauthenticated_returns_401(dev_integration_settings):
    app = create_app(
        settings=dev_integration_settings,
        databases=SimpleNamespace(
            price_sessions=lambda: _Sessions(_IntegrationSession(uuid4(), TECH_COE_EMAIL)),
            project_sessions=lambda: _Sessions(_IntegrationSession(uuid4(), TECH_COE_EMAIL)),
            dispose=lambda: None,
        ),
    )
    with TestClient(app, base_url='http://localhost') as client:
        resp = client.get(f'/pricing-cases/{uuid4()}/approvals/submit-preview')
        assert resp.status_code == 401


def test_version_repository_provisional_contract_accepts_catalog_rows():
    session = _IntegrationSession(uuid4(), TECH_COE_EMAIL)
    assert VersionRepository(session).provisional_contract() is True