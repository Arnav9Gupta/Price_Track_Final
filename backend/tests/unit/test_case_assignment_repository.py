"""CaseAssignmentRepository uses only verified pt.case_assignment columns."""
from uuid import uuid4

from price_track.repositories.case_assignments import CaseAssignmentRepository


class CaptureSession:
    def __init__(self, rows=None):
        self.sql = None
        self.rows = rows or []

    def execute(self, sql, params=None):
        self.sql = str(sql)
        self.params = params

        class Result:
            def __init__(self, rows):
                self._rows = rows

            def mappings(self):
                return self

            def __iter__(self):
                return iter(self._rows)

        return Result(self.rows)


def test_query_uses_verified_columns_only():
    session = CaptureSession(
        [
            {
                'assignment_id': uuid4(),
                'case_id': uuid4(),
                'user_id': uuid4(),
                'assignment_role': 'Sales',
                'assigned_at': '2026-01-01',
            }
        ]
    )
    case = uuid4()
    user = uuid4()
    repo = CaseAssignmentRepository(session)
    assert repo.has_active_assignment(case, user)
    assert 'revoked_at' not in session.sql
    assert 'assignment_id' in session.sql and 'assigned_at' in session.sql
    assert session.params == {'case_id': str(case), 'user_id': str(user)}


def test_no_row_denies_assignment():
    session = CaptureSession([])
    repo = CaseAssignmentRepository(session)
    assert not repo.has_active_assignment(uuid4(), uuid4())


def test_has_assignment_role_exact_match():
    case = uuid4()
    user = uuid4()
    session = CaptureSession(
        [
            {
                'assignment_id': uuid4(),
                'case_id': case,
                'user_id': user,
                'assignment_role': 'Tech COE',
                'assigned_at': '2026-01-01',
            }
        ]
    )
    repo = CaseAssignmentRepository(session)
    assert repo.has_assignment_role(case, user, 'Tech COE')
    assert not repo.has_assignment_role(case, user, 'Sales')