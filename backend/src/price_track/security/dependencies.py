from dataclasses import dataclass
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from price_track.security.local_auth import session_claims


@dataclass(frozen=True)
class Principal:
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
    def check(principal: Principal = Depends(authenticated_principal)) -> Principal:
        if role not in principal.roles:
            raise HTTPException(403, 'Forbidden')
        return principal
    return check
