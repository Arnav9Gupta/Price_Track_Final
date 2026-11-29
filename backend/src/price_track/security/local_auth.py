"""Explicit local development login; no browser supplied identity is trusted."""
import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

COOKIE = 'pt_dev_session'
router = APIRouter(prefix='/auth', tags=['authentication'])


def _bytes(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def _encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _key(settings):
    return settings.dev_session_signing_key.get_secret_value().encode('utf-8')


def _verify_password(password, encoded):
    try:
        rounds, salt, digest = encoded.split(':', 2)
        rounds = int(rounds)
        if not 200000 <= rounds <= 1000000:
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), _bytes(salt), rounds)
        return hmac.compare_digest(actual, _bytes(digest))
    except (ValueError, TypeError):
        return False


def _same_origin(request):
    origin = request.headers.get('origin')
    if origin and origin != str(request.base_url).rstrip('/'):
        raise HTTPException(403, 'Cross-origin authentication request blocked')


def _local_request(request):
    if (request.url.hostname not in ('localhost', '127.0.0.1', '::1')
            or not request.client or request.client.host not in ('127.0.0.1', '::1')):
        raise HTTPException(403, 'Development login requires a local browser')


def session_claims(request):
    settings = request.app.state.settings
    if not settings.dev_auth_enabled or settings.app_env != 'development':
        raise HTTPException(401, 'Authentication is not configured')
    _local_request(request)
    token = request.cookies.get(COOKIE, '')
    try:
        body, signature = token.split('.', 1)
        expected = hmac.new(_key(settings), body.encode('ascii'), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _bytes(signature)):
            raise ValueError('signature')
        claims = json.loads(_bytes(body))
        if claims['exp'] <= time.time() or claims['email'] != settings.dev_auth_email:
            raise ValueError('expired or changed configuration')
        UUID(claims['sub'])
    except (ValueError, KeyError, TypeError, UnicodeError, binascii.Error):
        raise HTTPException(401, 'Sign in required') from None
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        _same_origin(request)
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), claims['csrf']):
            raise HTTPException(403, 'CSRF token required')
    return claims


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post('/login')
def login(payload: LoginRequest, request: Request, response: Response):
    _local_request(request)
    _same_origin(request)
    settings = request.app.state.settings
    if not settings.dev_auth_enabled or settings.app_env != 'development':
        raise HTTPException(401, 'Development login is disabled')
    if payload.email != settings.dev_auth_email or not _verify_password(
        payload.password, settings.dev_auth_password_hash.get_secret_value()
    ):
        raise HTTPException(401, 'Invalid credentials')
    with request.app.state.databases.price_sessions() as session:
        rows = session.execute(text('''SELECT id FROM dbo.auth_users
            WHERE email=:email AND status=N'active' '''), {'email':payload.email}).scalars().all()
    if len(rows) != 1:
        raise HTTPException(401, 'Synthetic source identity is unavailable')
    claims = dict(sub=str(UUID(str(rows[0]))), email=payload.email,
                  csrf=secrets.token_urlsafe(32), exp=int(time.time()) + 1800)
    body = _encode(json.dumps(claims, separators=(',', ':')).encode())
    signature = _encode(hmac.new(_key(settings), body.encode(), hashlib.sha256).digest())
    response.set_cookie(COOKIE, body+'.'+signature, max_age=1800, httponly=True,
                        secure=request.url.scheme == 'https', samesite='strict', path='/')
    return {'signed_in': True, 'expires_in': 1800}


@router.get('/session')
def session_info(request: Request):
    claims = session_claims(request)
    return {
        'signed_in': True,
        'csrf_token': claims['csrf'],
        'expires_at': claims['exp'],
        'user_id': claims['sub'],
        'email': claims['email'],
    }


@router.post('/logout')
def logout(request: Request, response: Response):
    session_claims(request)
    response.delete_cookie(COOKIE, path='/', samesite='strict')
    return {'signed_in': False}
