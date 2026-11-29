"""Global permission grants (dbo.access_* on PriceTrack_Dev); deny-by-default.

Verified dbo.user_roles columns: user_id, role, is_active.
Verified dbo.access_role: role_key, is_active.
Join contract: user_roles.role must equal access_role.role_key (same string domain; unpopulated today).
"""
from uuid import UUID
from sqlalchemy import text


class AccessControlRepository:
    def __init__(self, session):
        self.session = session

    def user_has_permission(self, user_id: UUID, permission_key: str) -> bool:
        """True only when an active role assignment grants the permission explicitly."""
        row = self.session.execute(
            text(
                '''
            SELECT COUNT_BIG(*) FROM dbo.user_roles AS ur
            JOIN dbo.access_role AS r ON r.role_key = ur.role AND r.is_active = 1
            JOIN dbo.access_role_permission AS rp ON rp.role_key = r.role_key
            JOIN dbo.access_permission AS p ON p.permission_key = rp.permission_key
            WHERE ur.user_id=:user_id AND ur.is_active = 1 AND p.permission_key=:perm
            '''
            ),
            {'user_id': str(user_id), 'perm': permission_key},
        ).scalar_one()
        return int(row) > 0