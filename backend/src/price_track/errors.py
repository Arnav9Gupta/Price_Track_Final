"""Responses never disclose ODBC messages, connection strings or SQL text."""
import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from price_track.diagnostics.request_trace import trace_enabled, trace_exception

_log = logging.getLogger('price_track.errors')


async def unhandled_error(request: Request, error: Exception) -> JSONResponse:
    settings = getattr(request.app.state, 'settings', None)
    app_env = getattr(settings, 'app_env', None) if settings else None
    request_id = getattr(request.state, 'request_id', None)
    if trace_enabled(app_env):
        trace_exception(
            request_id=request_id,
            phase='unhandled_exception_handler',
            exc=error,
            app_env=app_env,
            hypothesis_id='E',
        )
    else:
        _log.exception(
            'unhandled_exception request_id=%s path=%s',
            request_id,
            request.url.path,
        )
    return JSONResponse({'detail': 'Internal server error'}, status_code=500)
