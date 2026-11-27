"""Project Tracker reviewer discovery; SELECT only on the project session."""
from sqlalchemy import text


class ReviewerDirectory:
    def __init__(self, project_session):
        self.session = project_session

    def assignments(self, role_key):
        """Return assignments with an enabled role, without presuming authority."""
        return [dict(row) for row in self.session.execute(text('''
            SELECT a.id, a.user_id, a.role_key, a.scope_type, a.scope_key,
                   a.scope_key_norm, a.starts_at, a.ends_at, a.revoked_at
            FROM dbo.access_assignment AS a
            JOIN dbo.access_role AS r ON r.role_key=a.role_key
            WHERE a.role_key=:role AND r.is_active=1
            ORDER BY a.user_id, a.id
        '''), {'role': role_key}).mappings()]

    def grants(self, role_key, permission_key):
        """Only an explicit permission record plus role grant counts."""
        return bool(self.session.execute(text('''
            SELECT 1 FROM dbo.access_role_permission AS rp
            JOIN dbo.access_permission AS p ON p.permission_key=rp.permission_key
            WHERE rp.role_key=:role AND p.permission_key=:permission
        '''), {'role': role_key, 'permission': permission_key}).first())
