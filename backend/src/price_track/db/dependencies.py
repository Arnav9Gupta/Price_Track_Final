from collections.abc import Iterator

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from price_track.diagnostics.request_trace import trace_enabled, trace_event, trace_exception


def price_session(request: Request) -> Iterator[Session]:
    settings = getattr(request.app.state, 'settings', None)
    app_env = getattr(settings, 'app_env', None) if settings else None
    request_id = getattr(request.state, 'request_id', None)
    submit_preview = '/approvals/submit-preview' in request.url.path
    try:
        with request.app.state.databases.price_sessions() as session:
            if trace_enabled(app_env) and submit_preview:
                trace_event(
                    event='price_session_open',
                    request_id=request_id,
                    app_env=app_env,
                    hypothesis_id='C',
                )
            yield session
    except HTTPException:
        raise
    except Exception as exc:
        if trace_enabled(app_env) and submit_preview:
            trace_exception(
                request_id=request_id,
                phase='price_session_provider',
                exc=exc,
                app_env=app_env,
                hypothesis_id='C',
            )
        raise


def project_session(request: Request) -> Iterator[Session]:
    with request.app.state.databases.project_sessions() as session:
        yield session
