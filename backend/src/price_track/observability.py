import logging
import uuid

from fastapi import Request

from price_track.diagnostics.request_trace import trace_enabled, trace_event, trace_exception

_log = logging.getLogger('price_track.http')


def configure_logging(level: str) -> None:
    logging.basicConfig(level=level, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)


def _app_env(request: Request) -> str | None:
    settings = getattr(request.app.state, 'settings', None)
    return getattr(settings, 'app_env', None) if settings else None


def _trace_submit_preview(request: Request) -> bool:
    return '/approvals/submit-preview' in request.url.path


async def correlation_id(request: Request, call_next):
    incoming = request.headers.get('x-request-id') or request.headers.get('X-Request-ID')
    request.state.request_id = incoming.strip() if incoming else str(uuid.uuid4())
    app_env = _app_env(request)
    if trace_enabled(app_env) and _trace_submit_preview(request):
        trace_event(
            event='request_arrival',
            request_id=request.state.request_id,
            app_env=app_env,
            hypothesis_id='E',
            method=request.method,
            path=request.url.path,
            client_host=getattr(request.client, 'host', None),
            host=request.url.hostname,
        )
    try:
        response = await call_next(request)
    except Exception as exc:
        if trace_enabled(app_env) and _trace_submit_preview(request):
            trace_exception(
                request_id=request.state.request_id,
                phase='middleware_call_next',
                exc=exc,
                app_env=app_env,
                hypothesis_id='E',
            )
        raise
    if trace_enabled(app_env) and _trace_submit_preview(request):
        trace_event(
            event='request_complete',
            request_id=request.state.request_id,
            app_env=app_env,
            hypothesis_id='E',
            status_code=response.status_code,
        )
    response.headers['X-Request-ID'] = request.state.request_id
    return response
