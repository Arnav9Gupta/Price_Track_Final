"""Project Track global permission grants (dbo.access_*); deny-by-default."""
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
            JOIN dbo.access_role AS r ON r.role_key = ur.role_key AND r.is_active = 1
            JOIN dbo.access_role_permission AS rp ON rp.role_key = r.role_key
            JOIN dbo.access_permission AS p ON p.permission_key = rp.permission_key
            WHERE ur.user_id=:user_id AND ur.is_active = 1 AND p.permission_key=:perm
            '''
            ),
            {'user_id': str(user_id), 'perm': permission_key},
        ).scalar_one()
        return int(row) > 0