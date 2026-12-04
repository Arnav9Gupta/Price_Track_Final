#!/usr/bin/env python3
"""
Local authenticated submit-preview diagnostics (read-only; no POST submit).

PowerShell (from Price_Track_Final\\backend, venv active, API running on :8000):

    $env:PYTHONPATH = (Resolve-Path .\\src).Path
    .\\venv\\Scripts\\python.exe scripts\\diagnose_submit_preview.py

Optional:

    .\\venv\\Scripts\\python.exe scripts\\diagnose_submit_preview.py --email aarav.rao@example.com

Requires development auth and a running FastAPI process for HTTP checks.
In-process stages use .env settings and SQL Server directly (no cookies stored).
"""
from __future__ import annotations

import argparse
import getpass
import json
import sys
import urllib.error
import urllib.request
import uuid
from http.cookiejar import CookieJar
from uuid import UUID

DEFAULT_CASE_ID = 'e44070b4-c7cd-51a9-be17-f01816d3c9da'
DEFAULT_TECH_COE_EMAIL = 'aarav.rao@example.com'
DIRECT_API = 'http://127.0.0.1:8000'
VITE_PROXY = 'http://localhost:5173'


def _ensure_src_path() -> None:
    backend_root = __import__('pathlib').Path(__file__).resolve().parents[1]
    src = backend_root / 'src'
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


def _sanitize_body(raw: bytes | None, limit: int = 1200) -> str:
    if not raw:
        return ''
    text = raw.decode('utf-8', errors='replace')[:limit]
    for token in ('password', 'pt_dev_session', 'csrf', 'DRIVER=', 'SERVER=', 'Trusted_Connection'):
        if token.lower() in text.lower():
            return '(response redacted — may contain session material)'
    return text


def _classify_http(status: int, body: str) -> str:
    if status == 401:
        return 'authentication'
    if status == 403:
        return 'authorization'
    if status == 503 and 'database unavailable' in body.lower():
        return 'database_sqlalchemy (mapped 503)'
    if status == 422:
        return 'application_validation'
    if status >= 500:
        return 'application_unhandled'
    if status >= 400:
        return 'application_http'
    return 'success'


def _json_request(
    *,
    url: str,
    method: str,
    jar: CookieJar,
    correlation_id: str,
    body: dict | None = None,
    origin: str,
) -> tuple[int, str, dict[str, str]]:
    data = None if body is None else json.dumps(body).encode('utf-8')
    headers = {
        'Accept': 'application/json',
        'X-Request-ID': correlation_id,
        'Origin': origin,
    }
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        with opener.open(req, timeout=60) as resp:
            payload = resp.read()
            return resp.status, _sanitize_body(payload), dict(resp.headers.items())
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        return exc.code, _sanitize_body(payload), dict(exc.headers.items())
    except urllib.error.URLError as exc:
        return 0, f'connection_error: {exc.reason}', {}


def _print_http_block(title: str, base: str, path: str, jar: CookieJar, origin: str) -> None:
    correlation = str(uuid.uuid4())
    url = f'{base.rstrip("/")}{path}'
    print(f'\n=== {title} ===')
    print(f'URL: {url}')
    print(f'correlation_id (X-Request-ID): {correlation}')
    status, body, headers = _json_request(
        url=url,
        method='GET',
        jar=jar,
        correlation_id=correlation,
        origin=origin,
    )
    response_cid = headers.get('X-Request-ID') or headers.get('x-request-id') or correlation
    layer = _classify_http(status, body)
    print(f'status: {status}')
    print(f'layer: {layer}')
    print(f'response_correlation_id: {response_cid}')
    if status == 0:
        print('detail: proxy or network failure — is Vite dev:live / uvicorn running?')
    else:
        print(f'body (sanitized): {body[:800]}')


def _http_diagnostics(email: str, password: str, case_id: str) -> None:
    jar = CookieJar()
    login_cid = str(uuid.uuid4())
    print('\n=== HTTP authentication (development login) ===')
    status, body, headers = _json_request(
        url=f'{DIRECT_API}/auth/login',
        method='POST',
        jar=jar,
        correlation_id=login_cid,
        body={'email': email, 'password': password},
        origin=DIRECT_API,
    )
    print(f'POST {DIRECT_API}/auth/login → status={status} layer={_classify_http(status, body)}')
    if status != 200:
        print(f'body: {body}')
        print('Aborting HTTP submit-preview checks (authentication failed).')
        return

    session_status, session_body, _ = _json_request(
        url=f'{DIRECT_API}/auth/session',
        method='GET',
        jar=jar,
        correlation_id=str(uuid.uuid4()),
        origin=DIRECT_API,
    )
    print(f'GET /auth/session → status={session_status}')
    if session_status == 200:
        try:
            parsed = json.loads(session_body) if session_body and not session_body.startswith('(') else {}
            print(f"active_email: {parsed.get('email')!r} user_id: {parsed.get('user_id')!r}")
        except json.JSONDecodeError:
            pass

    path = f'/pricing-cases/{case_id}/approvals/submit-preview'
    _print_http_block('Direct FastAPI submit-preview', DIRECT_API, path, jar, DIRECT_API)
    _print_http_block('Vite proxy submit-preview (requires npm run dev:live)', VITE_PROXY, path, jar, VITE_PROXY)


def _in_process_diagnostics(email: str, case_id: UUID) -> None:
    from price_track.config import get_settings
    from price_track.db.connections import create_connections
    from price_track.diagnostics.submit_preview_local import run_submit_preview_diagnostics

    settings = get_settings()
    print('\n=== In-process read-only submit-preview stages ===')
    print(f'configured_database: {settings.price_track_database}')
    print(f'app_env: {settings.app_env}')
    print(f'case_id: {case_id}')
    print(f'persona_email: {email}')

    databases = create_connections(settings)
    try:
        results = run_submit_preview_diagnostics(
            case_id=case_id,
            email=email,
            price_sessions_factory=databases.price_sessions,
            project_sessions_factory=databases.project_sessions,
        )
        failed = [r for r in results if not r.ok]
        print('\n--- Summary ---')
        print(f'stages_run: {len(results)} failed: {len(failed)}')
        if failed:
            print('First failure:', failed[0].name)
    finally:
        databases.dispose()


def main() -> int:
    _ensure_src_path()
    parser = argparse.ArgumentParser(description='Authenticated submit-preview diagnostics (read-only).')
    parser.add_argument('--case-id', default=DEFAULT_CASE_ID)
    parser.add_argument('--email', default=DEFAULT_TECH_COE_EMAIL, help='Tech COE dev persona email')
    parser.add_argument('--skip-http', action='store_true', help='Only run in-process SQL stages')
    parser.add_argument('--skip-in-process', action='store_true', help='Only run HTTP checks against running API')
    args = parser.parse_args()

    try:
        case_uuid = UUID(args.case_id)
    except ValueError:
        print(f'Invalid case UUID: {args.case_id}', file=sys.stderr)
        return 2

    print('Price Track submit-preview diagnostic (no approval records will be created).')
    password = getpass.getpass(f'Password for {args.email} (input hidden): ')

    if not args.skip_http:
        _http_diagnostics(args.email, password, args.case_id)

    if not args.skip_in_process:
        _in_process_diagnostics(args.email, case_uuid)

    print(
        '\nTracing: set PT_DEBUG_TRACE=1 (or app_env=development) before uvicorn to emit '
        'request_trace / approval_sql_failure / [PT-submit-trace] lines on matching HTTP traffic.',
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())