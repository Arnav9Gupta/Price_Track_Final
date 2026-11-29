"""Read-only case assignment discovery for case-scoped authorization.

Verified PriceTrack_Dev.pt.case_assignment (SSMS, 2026-11):
  assignment_id, case_id, user_id, assignment_role, assigned_at

No revocation column exists. A matching row is treated as the only verified evidence of
case-scoped read access. Do not infer validity beyond an exact case_id + user_id match.
"""
from uuid import UUID
from sqlalchemy import text


class CaseAssignmentRepository:
    def __init__(self, session):
        self.session = session

    def active_assignments(self, case_id: UUID, user_id: UUID) -> list[dict]:
        """Return assignment rows for the user on the case, or empty if none."""
        return [
            dict(row)
            for row in self.session.execute(
                text(
                    '''
            SELECT assignment_id, case_id, user_id, assignment_role, assigned_at
            FROM pt.case_assignment
            WHERE case_id=:case_id AND user_id=:user_id
            '''
                ),
                {'case_id': str(case_id), 'user_id': str(user_id)},
            ).mappings()
        ]

    def has_active_assignment(self, case_id: UUID, user_id: UUID) -> bool:
        return bool(self.active_assignments(case_id, user_id))

    def has_assignment_role(self, case_id: UUID, user_id: UUID, assignment_role: str) -> bool:
        role = (assignment_role or '').strip()
        if not role:
            return False
        return any((row.get('assignment_role') or '').strip() == role for row in self.active_assignments(case_id, user_id))