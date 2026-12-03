from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.db.dependencies import price_session
from price_track.diagnostics.request_trace import trace_enabled, trace_event, trace_exception
from price_track.repositories.access_control import AccessControlRepository
from price_track.security.local_auth import session_claims


@dataclass(frozen=True)
class Principal:
    """Session identity. Permission grants use require_permission (dbo.access_*), not roles."""

    user_id: UUID
    roles: frozenset[str]
    email: str = ''
    actor_user_id: UUID | None = None


def authenticated_principal(request: Request) -> Principal:
    settings = getattr(getattr(request.app, 'state', None), 'settings', None)
    app_env = getattr(settings, 'app_env', None)
    request_id = getattr(getattr(request, 'state', None), 'request_id', None)
    submit_preview = '/approvals/submit-preview' in getattr(getattr(request, 'url', None), 'path', '')
    try:
        claims = session_claims(request)
    except HTTPException as exc:
        if trace_enabled(app_env) and submit_preview:
            trace_event(
                event='auth_dependency_failed',
                request_id=request_id,
                app_env=app_env,
                hypothesis_id='A',
                status=exc.status_code,
                detail=str(exc.detail)[:120],
            )
        raise
    try:
        with request.app.state.databases.price_sessions() as session:
            active = session.execute(text('''SELECT COUNT_BIG(*) FROM dbo.auth_users
                WHERE id=:id AND email=:email AND status=N'active' '''),
                {'id':claims['sub'],'email':claims['email']}).scalar_one()
    except Exception as exc:
        if trace_enabled(app_env) and submit_preview:
            trace_exception(
                request_id=request_id,
                phase='authenticated_principal_db',
                exc=exc,
                app_env=app_env,
                hypothesis_id='A',
            )
        raise
    if active != 1:
        if trace_enabled(app_env) and submit_preview:
            trace_event(
                event='auth_dependency_inactive',
                request_id=request_id,
                app_env=app_env,
                hypothesis_id='A',
                email_domain=(str(claims.get('email', '')).rsplit('@', 1)[-1]),
            )
        raise HTTPException(401, 'Synthetic source identity is no longer active')
    # No approval or case-creation role is inferred from an active account.
    actor = claims.get('actor_sub')
    principal = Principal(
        UUID(claims['sub']),
        frozenset(),
        email=str(claims.get('email', '')),
        actor_user_id=UUID(actor) if actor else None,
    )
    if trace_enabled(app_env) and submit_preview:
        trace_event(
            event='auth_dependency_ok',
            request_id=request_id,
            app_env=app_env,
            hypothesis_id='A',
            user_id=str(principal.user_id),
            email_domain=principal.email.rsplit('@', 1)[-1] if principal.email else '',
            actor_user_id=str(principal.actor_user_id) if principal.actor_user_id else None,
        )
    return principal


def require_role(role: str):
    """Legacy helper — Principal.roles is not populated from the database."""

    def check(principal: Principal = Depends(authenticated_principal)) -> Principal:
        if role not in principal.roles:
            raise HTTPException(403, 'Forbidden')
        return principal
    return check


def require_permission(permission_key: str):
    """Deny-by-default global permission check (dbo.user_roles → access_role_permission)."""

    def check(
        principal: Principal = Depends(authenticated_principal),
        session: Session = Depends(price_session),
    ) -> Principal:
        if not AccessControlRepository(session).user_has_permission(principal.user_id, permission_key):
            raise HTTPException(403, 'Forbidden')
        return principal

    return check
