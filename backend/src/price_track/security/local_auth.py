"""Explicit local development login; no browser supplied identity is trusted."""
import base64
import binascii
import hashlib
import hmac
import json
import logging
import secrets
import time
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

from price_track.policies.local_dev_nine_personas import is_nine_persona_email
from price_track.security.stored_password import (
    PasswordVerificationOutcome,
    diagnose_stored_password,
    hash_storage_format,
    verify_pbkdf2_sha256,
    verify_stored_password,
)

COOKIE = 'pt_dev_session'
router = APIRouter(prefix='/auth', tags=['authentication'])
_log = logging.getLogger('price_track.auth.dev_login')


def _bytes(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def _encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _key(settings):
    return settings.dev_session_signing_key.get_secret_value().encode('utf-8')


def development_auth_enabled(settings) -> bool:
    if settings.app_env != 'development' or not settings.dev_session_signing_key:
        return False
    return bool(settings.dev_auth_enabled or settings.dev_multi_account_auth_enabled)


def _same_origin(request):
    origin = request.headers.get('origin')
    if origin and origin != str(request.base_url).rstrip('/'):
        raise HTTPException(403, 'Cross-origin authentication request blocked')


def _local_request(request):
    if (request.url.hostname not in ('localhost', '127.0.0.1', '::1')
            or not request.client or request.client.host not in ('127.0.0.1', '::1')):
        raise HTTPException(403, 'Development login requires a local browser')


def _validate_claims(settings, claims):
    if claims['exp'] <= time.time():
        raise ValueError('expired')
    UUID(claims['sub'])
    if settings.dev_multi_account_auth_enabled:
        if not is_nine_persona_email(claims.get('email')):
            raise ValueError('persona email')
        if claims.get('actor_sub'):
            UUID(claims['actor_sub'])
    elif settings.dev_auth_enabled:
        if claims['email'] != settings.dev_auth_email:
            raise ValueError('email')


def session_claims(request):
    settings = request.app.state.settings
    if not development_auth_enabled(settings):
        raise HTTPException(401, 'Authentication is not configured')
    _local_request(request)
    token = request.cookies.get(COOKIE, '')
    try:
        body, signature = token.split('.', 1)
        expected = hmac.new(_key(settings), body.encode('ascii'), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _bytes(signature)):
            raise ValueError('signature')
        claims = json.loads(_bytes(body))
        _validate_claims(settings, claims)
    except (ValueError, KeyError, TypeError, UnicodeError, binascii.Error):
        raise HTTPException(401, 'Sign in required') from None
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        _same_origin(request)
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), claims['csrf']):
            raise HTTPException(403, 'CSRF token required')
    return claims


def _set_session_cookie(request: Request, response: Response, settings, claims: dict):
    body = _encode(json.dumps(claims, separators=(',', ':')).encode())
    signature = _encode(hmac.new(_key(settings), body.encode(), hashlib.sha256).digest())
    response.set_cookie(
        COOKIE,
        body + '.' + signature,
        max_age=1800,
        httponly=True,
        secure=request.url.scheme == 'https',
        samesite='strict',
        path='/',
    )


class LoginRequest(BaseModel):
    email: str
    password: str


class PersonaSwitchRequest(BaseModel):
    email: str


def _email_domain_for_log(email: str) -> str:
    parts = email.rsplit('@', 1)
    return parts[1] if len(parts) == 2 else 'invalid'


def _dev_login_context(settings) -> dict:
    return {
        'price_track_database': settings.price_track_database,
        'multi_account': settings.dev_multi_account_auth_enabled,
        'single_account_env': settings.dev_auth_enabled,
    }


def _authenticate_multi_account(request: Request, email: str, password: str):
    settings = request.app.state.settings
    normalized = email.strip().lower()
    ctx = _dev_login_context(settings)
    if not is_nine_persona_email(normalized):
        _log.info(
            'dev_login_failed reason=persona_not_on_roster email_domain=%s price_track_database=%s',
            _email_domain_for_log(normalized),
            ctx['price_track_database'],
        )
        raise HTTPException(401, 'Invalid credentials')
    with request.app.state.databases.price_sessions() as session:
        user = session.execute(
            text(
                '''
            SELECT id
            FROM dbo.auth_users
            WHERE LOWER(email) = :email AND status = N'active'
            '''
            ),
            {'email': normalized},
        ).mappings().first()
        if not user:
            _log.info(
                'dev_login_failed reason=account_not_found email_domain=%s price_track_database=%s',
                _email_domain_for_log(normalized),
                ctx['price_track_database'],
            )
            raise HTTPException(401, 'Invalid credentials')
        user_id = user['id']
        cred = session.execute(
            text(
                '''
            SELECT password_hash, password_algorithm
            FROM dbo.auth_password_credentials
            WHERE user_id = :user_id
            '''
            ),
            {'user_id': user_id},
        ).mappings().first()
    if not cred:
        _log.info(
            'dev_login_failed reason=credential_row_missing user_id=%s email_domain=%s price_track_database=%s',
            user_id,
            _email_domain_for_log(normalized),
            ctx['price_track_database'],
        )
        raise HTTPException(401, 'Invalid credentials')
    outcome = diagnose_stored_password(
        password, cred['password_algorithm'], cred['password_hash']
    )
    fmt = hash_storage_format(cred['password_algorithm'], cred['password_hash'])
    algo = (cred['password_algorithm'] or '').strip().lower()
    if outcome == PasswordVerificationOutcome.UNSUPPORTED_ALGORITHM:
        _log.warning(
            'dev_login_failed reason=unsupported_hash_algorithm password_algorithm=%s hash_format=%s '
            'email_domain=%s price_track_database=%s',
            algo or '(empty)',
            fmt,
            _email_domain_for_log(normalized),
            ctx['price_track_database'],
        )
        raise HTTPException(401, 'Invalid credentials')
    if outcome == PasswordVerificationOutcome.MALFORMED_ENCODING:
        _log.warning(
            'dev_login_failed reason=malformed_hash_encoding password_algorithm=%s hash_format=%s '
            'email_domain=%s price_track_database=%s',
            algo or '(empty)',
            fmt,
            _email_domain_for_log(normalized),
            ctx['price_track_database'],
        )
        raise HTTPException(401, 'Invalid credentials')
    if outcome == PasswordVerificationOutcome.PASSWORD_MISMATCH:
        _log.info(
            'dev_login_failed reason=password_mismatch password_algorithm=%s hash_format=%s '
            'email_domain=%s price_track_database=%s',
            algo or '(empty)',
            fmt,
            _email_domain_for_log(normalized),
            ctx['price_track_database'],
        )
        raise HTTPException(401, 'Invalid credentials')
    return UUID(str(user_id)), normalized


@router.post('/login')
def login(payload: LoginRequest, request: Request, response: Response):
    _local_request(request)
    _same_origin(request)
    settings = request.app.state.settings
    if not development_auth_enabled(settings):
        _log.warning(
            'dev_login_failed reason=development_auth_disabled app_env=%s multi_account=%s single_account=%s',
            settings.app_env,
            settings.dev_multi_account_auth_enabled,
            settings.dev_auth_enabled,
        )
        raise HTTPException(401, 'Development login is disabled')

    user_id: UUID
    session_email: str

    if settings.dev_multi_account_auth_enabled:
        user_id, session_email = _authenticate_multi_account(request, payload.email, payload.password)
    elif settings.dev_auth_enabled:
        env_email = (settings.dev_auth_email or '').strip()
        if payload.email.strip() != env_email or not verify_pbkdf2_sha256(
            payload.password, settings.dev_auth_password_hash.get_secret_value()
        ):
            if payload.email.strip() != env_email:
                _log.info(
                    'dev_login_failed reason=single_account_email_mismatch email_domain=%s '
                    'configured_domain=%s price_track_database=%s',
                    _email_domain_for_log(payload.email.strip().lower()),
                    _email_domain_for_log(env_email.lower()),
                    settings.price_track_database,
                )
            else:
                _log.info(
                    'dev_login_failed reason=single_account_password_mismatch price_track_database=%s',
                    settings.price_track_database,
                )
            raise HTTPException(401, 'Invalid credentials')
        with request.app.state.databases.price_sessions() as session:
            rows = session.execute(
                text("SELECT id FROM dbo.auth_users WHERE email=:email AND status=N'active'"),
                {'email': payload.email},
            ).scalars().all()
        if len(rows) != 1:
            raise HTTPException(401, 'Synthetic source identity is unavailable')
        user_id = UUID(str(rows[0]))
        session_email = payload.email
    else:
        raise HTTPException(401, 'Development login is disabled')

    claims = dict(
        sub=str(user_id),
        email=session_email,
        csrf=secrets.token_urlsafe(32),
        exp=int(time.time()) + 1800,
    )
    _set_session_cookie(request, response, settings, claims)
    return {'signed_in': True, 'expires_in': 1800}


@router.post('/persona')
def switch_persona(payload: PersonaSwitchRequest, request: Request, response: Response):
    _local_request(request)
    _same_origin(request)
    settings = request.app.state.settings
    if not settings.dev_multi_account_auth_enabled:
        raise HTTPException(403, 'Persona switching is disabled')
    claims = session_claims(request)
    actor_sub = claims.get('actor_sub') or claims['sub']
    if not is_nine_persona_email(claims.get('email')):
        raise HTTPException(403, 'Persona switching is limited to development identities')
    target_email = payload.email.strip().lower()
    if not is_nine_persona_email(target_email):
        raise HTTPException(422, 'Unknown development persona')
    with request.app.state.databases.price_sessions() as session:
        rows = session.execute(
            text(
                "SELECT id FROM dbo.auth_users WHERE LOWER(email)=:email AND status=N'active'"
            ),
            {'email': target_email},
        ).scalars().all()
    if len(rows) != 1:
        raise HTTPException(404, 'Persona account is not active')
    target_id = UUID(str(rows[0]))
    next_claims = dict(
        sub=str(target_id),
        email=target_email,
        actor_sub=actor_sub,
        csrf=secrets.token_urlsafe(32),
        exp=int(time.time()) + 1800,
    )
    _set_session_cookie(request, response, settings, next_claims)
    return {'switched': True, 'user_id': str(target_id), 'email': target_email, 'actor_user_id': actor_sub}


@router.get('/session')
def session_info(request: Request):
    claims = session_claims(request)
    financial_permission = False
    with request.app.state.databases.price_sessions() as session:
        from uuid import UUID

        from price_track.repositories.financial_access import FinancialAccessRepository

        financial_permission = FinancialAccessRepository(session).user_can_view_costs(
            UUID(claims['sub']),
            email=str(claims.get('email', '')),
        )
    return {
        'signed_in': True,
        'csrf_token': claims['csrf'],
        'expires_at': claims['exp'],
        'user_id': claims['sub'],
        'email': claims['email'],
        'actor_user_id': claims.get('actor_sub'),
        'financial_permission': financial_permission,
    }


@router.post('/logout')
def logout(request: Request, response: Response):
    session_claims(request)
    response.delete_cookie(COOKIE, path='/', samesite='strict')
    return {'signed_in': False}