"""Development-only HTTP request tracing (no secrets, no credentials)."""
from __future__ import annotations

import json
import logging
import os
import time
import traceback
from typing import Any

_log = logging.getLogger('price_track.request_trace')

DEBUG_LOG_PATH = os.environ.get('PT_DEBUG_LOG', r'd:\Price Tracker\.cursor\debug-59d6e5.log')
DEBUG_SESSION_ID = os.environ.get('PT_DEBUG_SESSION_ID', '59d6e5')


def _redact_text(value: str, limit: int = 500) -> str:
    text = value[:limit]
    for token in ('password', 'pwd', 'DRIVER=', 'SERVER=', 'Trusted_Connection', 'pt_dev_session'):
        if token.lower() in text.lower():
            return '(redacted)'
    return text


def _append_ndjson(payload: dict[str, Any]) -> None:
    # region agent log
    try:
        os.makedirs(os.path.dirname(DEBUG_LOG_PATH), exist_ok=True)
        line = json.dumps(payload, default=str) + '\n'
        with open(DEBUG_LOG_PATH, 'a', encoding='utf-8') as handle:
            handle.write(line)
    except OSError:
        pass
    # endregion


def trace_enabled(app_env: str | None) -> bool:
    return app_env == 'development' or os.environ.get('PT_DEBUG_TRACE', '').strip() == '1'


def trace_event(
    *,
    event: str,
    request_id: str | None,
    app_env: str | None = 'development',
    hypothesis_id: str | None = None,
    run_id: str | None = None,
    **data: Any,
) -> None:
    if not trace_enabled(app_env):
        return
    safe = {key: _redact_text(str(value)) if isinstance(value, str) else value for key, value in data.items()}
    message = f'request_trace event={event} request_id={request_id}'
    _log.info('%s %s', message, ' '.join(f'{k}={v}' for k, v in safe.items()))
    payload: dict[str, Any] = {
        'sessionId': DEBUG_SESSION_ID,
        'id': f'log_{int(time.time() * 1000)}_{event}',
        'timestamp': int(time.time() * 1000),
        'location': 'request_trace',
        'message': event,
        'data': {'request_id': request_id, **safe},
    }
    if hypothesis_id:
        payload['hypothesisId'] = hypothesis_id
    if run_id:
        payload['runId'] = run_id
    _append_ndjson(payload)


_CRITICAL_PHASES = frozenset(
    {
        'unhandled_exception_handler',
        'approval_service_construct',
        'approval_service_contract_probe',
        'authenticated_principal_db',
        'middleware_call_next',
        'price_session_provider',
    },
)


def trace_exception(
    *,
    request_id: str | None,
    phase: str,
    exc: BaseException,
    app_env: str | None = 'development',
    hypothesis_id: str | None = None,
) -> None:
    if not trace_enabled(app_env):
        return
    formatted = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    _log.error(
        'request_trace_exception request_id=%s phase=%s exc_type=%s message=%s\n%s',
        request_id,
        phase,
        type(exc).__name__,
        _redact_text(str(exc)),
        _redact_text(formatted, 4000),
    )
    # region agent log
    if phase in _CRITICAL_PHASES:
        print(
            f'[PT-submit-trace] request_id={request_id} phase={phase} '
            f'exc_type={type(exc).__name__} message={_redact_text(str(exc))[:240]}',
            flush=True,
        )
    # endregion
    trace_event(
        event='exception',
        request_id=request_id,
        app_env=app_env,
        hypothesis_id=hypothesis_id,
        phase=phase,
        exc_type=type(exc).__name__,
        message=_redact_text(str(exc)),
    )