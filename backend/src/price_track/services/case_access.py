"""Deny-by-default case-scoped authorization for pricing workspace reads and writes."""
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException

from price_track.repositories.access_control import AccessControlRepository
from price_track.repositories.case_assignments import CaseAssignmentRepository
from price_track.security.case_permissions import (
    PRICING_CASE_READ,
    PRICING_CASE_WRITE,
)


@dataclass(frozen=True)
class CaseAccessContext:
    case_id: UUID
    created_by: UUID
    draft_id: UUID
    draft_status: str


class _DenyAssignments:
    def has_active_assignment(self, case_id, user_id) -> bool:
        return False

    def active_assignments(self, case_id, user_id):
        return []


class _DenyAccessControl:
    def user_has_permission(self, user_id, permission_key) -> bool:
        return False


class CaseAccessService:
    """Combines verified rules only; does not infer authority from email or display names."""

    def __init__(self, session, principal, assignments=None, access_control=None):
        self.principal = principal
        sql_ready = session is not None and hasattr(session, 'execute')
        self.assignments = assignments or (
            CaseAssignmentRepository(session) if sql_ready else _DenyAssignments()
        )
        self.access_control = access_control or (
            AccessControlRepository(session) if sql_ready else _DenyAccessControl()
        )

    def _creator(self, created_by: UUID) -> bool:
        return str(created_by).lower() == str(self.principal.user_id).lower()

    def authorize(self, ctx: CaseAccessContext, *, write: bool) -> None:
        """Raise HTTPException when access is not authorized."""
        if write and ctx.draft_status != 'Editable':
            raise HTTPException(409, 'Working Draft is not editable')

        if self._creator(ctx.created_by):
            return

        if write:
            if self.access_control.user_has_permission(self.principal.user_id, PRICING_CASE_WRITE):
                return
            raise HTTPException(
                403,
                'Case write access is limited to the case creator until assignment write policy is verified',
            )

        # Read path: exact case assignment row (no revocation column on pt.case_assignment) or explicit read grant.
        if self.assignments.has_active_assignment(ctx.case_id, self.principal.user_id):
            return
        if self.access_control.user_has_permission(self.principal.user_id, PRICING_CASE_READ):
            return
        raise HTTPException(403, 'Case access is not authorized')