"""Multi-account dev login against synthetic passlib scrypt credentials."""
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from starlette.datastructures import URL

from price_track.policies.local_dev_nine_personas import NINE_DEV_PERSONA_EMAILS
from price_track.security import local_auth
from price_track.security.stored_password import verify_stored_password
from tests.unit.test_stored_password import _passlib_scrypt_mcf


class _FakeResult:
    def __init__(self, row):
        self._row = row

    def mappings(self):
        return self

    def first(self):
        return self._row


class _FakeSession:
    def __init__(self, users, creds):
        self.users = users
        self.creds = creds

    def execute(self, statement, params=None):
        sql = str(statement)
        if 'INNER JOIN dbo.auth_password_credentials' in sql:
            user = self.users.get(params['email'])
            credential = self.creds.get(user['id']) if user else None
            return _FakeResult({**user, **credential} if user and credential else None)
        if 'FROM dbo.auth_users' in sql and 'password' not in sql:
            email = params['email']
            user = self.users.get(email)
            return _FakeResult(user)
        if 'auth_password_credentials' in sql:
            user_id = params['user_id']
            return _FakeResult(self.creds.get(user_id))
        raise AssertionError(f'unexpected sql: {sql}')


class _FakeSessions:
    def __init__(self, session):
        self._session = session

    def __call__(self):
        return self

    def __enter__(self):
        return self._session

    def __exit__(self, *exc):
        return False


@pytest.fixture
def multi_settings(settings):
    return settings.model_copy(
        update={
            'dev_multi_account_auth_enabled': True,
            'dev_auth_enabled': False,
            'dev_session_signing_key': SecretStr('x' * 32),
            'app_env': 'development',
        }
    )


def _build_request(settings, session):
    return SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                settings=settings,
                databases=SimpleNamespace(price_sessions=_FakeSessions(session)),
            )
        ),
        url=URL('http://localhost:5173/auth/login'),
        headers={'origin': 'http://localhost:5173'},
        client=SimpleNamespace(host='127.0.0.1'),
        method='POST',
    )


def test_multi_account_login_passlib_scrypt(multi_settings):
    users = {}
    creds = {}
    for email in NINE_DEV_PERSONA_EMAILS:
        user_id = uuid4()
        password = f'{email.split("@")[0]}-local-dev'
        users[email] = {'id': user_id}
        creds[user_id] = {
            'password_algorithm': 'scrypt',
            'password_hash': _passlib_scrypt_mcf(password, salt_size=28),
        }
    session = _FakeSession(users, creds)
    email = 'aarav.rao@example.com'
    password = 'aarav.rao-local-dev'
    request = _build_request(multi_settings, session)
    user_id, session_email = local_auth._authenticate_multi_account(request, email, password)
    assert str(user_id) == str(users[email]['id'])
    assert session_email == email


def test_multi_account_login_wrong_password(multi_settings):
    email = 'aarav.rao@example.com'
    user_id = uuid4()
    password = 'aarav.rao-local-dev'
    session = _FakeSession(
        {email: {'id': user_id}},
        {user_id: {'password_algorithm': 'scrypt', 'password_hash': _passlib_scrypt_mcf(password)}},
    )
    request = _build_request(multi_settings, session)
    with pytest.raises(HTTPException) as err:
        local_auth._authenticate_multi_account(request, email, 'wrong-password')
    assert err.value.status_code == 401


def test_multi_account_login_werkzeug_still_works(multi_settings):
    from tests.unit.test_stored_password import _werkzeug_scrypt

    email = 'aarav.rao@example.com'
    user_id = uuid4()
    password = 'dev-password'
    encoded = _werkzeug_scrypt(password)
    assert verify_stored_password(password, 'scrypt', encoded)
    session = _FakeSession(
        {email: {'id': user_id}},
        {user_id: {'password_algorithm': 'scrypt', 'password_hash': encoded}},
    )
    request = _build_request(multi_settings, session)
    local_auth._authenticate_multi_account(request, email, password)
