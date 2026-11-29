"""AccessControlRepository must use verified dbo.user_roles columns (SSMS)."""
from uuid import uuid4

from price_track.repositories.access_control import AccessControlRepository


class CaptureSession:
    def __init__(self, count=0):
        self.sql = None
        self.count = count

    def execute(self, sql, params=None):
        self.sql = str(sql)
        self.params = params

        class Result:
            def __init__(self, count):
                self.count = count

            def scalar_one(self):
                return self.count

        return Result(self.count)


def test_permission_query_uses_role_not_role_key_on_user_roles():
    session = CaptureSession(0)
    repo = AccessControlRepository(session)
    user = uuid4()
    assert not repo.user_has_permission(user, 'pricing:case:read')
    assert session.count == 0
    assert 'ur.role_key' not in session.sql
    assert 'r.role_key=ur.role' in session.sql.replace(' ', '')
    assert 'ur.is_active' in session.sql
    assert 'dbo.access_role_permission' in session.sql


def test_permission_granted_only_when_count_positive():
    session = CaptureSession(1)
    repo = AccessControlRepository(session)
    assert repo.user_has_permission(uuid4(), 'pricing:case:write')