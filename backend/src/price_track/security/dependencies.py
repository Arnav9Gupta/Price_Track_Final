from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.db.dependencies import price_session
from price_track.repositories.access_control import AccessControlRepository
from price_track.security.local_auth import session_claims


@dataclass(frozen=True)
class Principal:
    """Session identity. Permission grants use require_permission (dbo.access_*), not roles."""

    user_id: UUID
    roles: frozenset[str]


def authenticated_principal(request: Request) -> Principal:
    claims = session_claims(request)
    with request.app.state.databases.price_sessions() as session:
        active = session.execute(text('''SELECT COUNT_BIG(*) FROM dbo.auth_users
            WHERE id=:id AND email=:email AND status=N'active' '''),
            {'id':claims['sub'],'email':claims['email']}).scalar_one()
    if active != 1:
        raise HTTPException(401, 'Synthetic source identity is no longer active')
    # No approval or case-creation role is inferred from an active account.
    return Principal(UUID(claims['sub']), frozenset())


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
