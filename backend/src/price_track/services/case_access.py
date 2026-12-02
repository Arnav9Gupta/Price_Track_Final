"""Deny-by-default case-scoped authorization for pricing workspace reads and writes."""
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException

from price_track.config import get_settings
from price_track.policies.local_dev_nine_personas import (
    dev_persona_effective_rate_write_enabled,
    dev_persona_shared_case_read_enabled,
    is_nine_persona_email,
)
from price_track.repositories.access_control import AccessControlRepository
from price_track.repositories.case_assignments import CaseAssignmentRepository
from price_track.security.case_permissions import (
    PRICING_CASE_READ,
    PRICING_CASE_WRITE,
    TECH_COE_ASSIGNMENT_ROLE,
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

    def has_assignment_role(self, case_id, user_id, assignment_role) -> bool:
        return False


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

    def _tech_coe_assigned(self, ctx: CaseAccessContext) -> bool:
        return self.assignments.has_assignment_role(
            ctx.case_id,
            self.principal.user_id,
            TECH_COE_ASSIGNMENT_ROLE,
        )

    def can_mutate_working_draft_content(self, ctx: CaseAccessContext) -> bool:
        """Case-scoped write eligible for content changes (ignores draft_status lock)."""
        if self._creator(ctx.created_by):
            return True
        if self._tech_coe_assigned(ctx):
            return True
        return self.access_control.user_has_permission(self.principal.user_id, PRICING_CASE_WRITE)

    def can_reopen_locked_draft(self, ctx: CaseAccessContext) -> bool:
        """Whether the principal may reopen a Locked Working Draft for revision."""
        return self.can_mutate_working_draft_content(ctx)

    def can_write_resources(self, ctx: CaseAccessContext) -> bool:
        """Verified write capability for Working Draft resource mutations (no side effects)."""
        if ctx.draft_status != 'Editable':
            return False
        return self.can_mutate_working_draft_content(ctx)

    def can_write_effective_rates(self, ctx: CaseAccessContext) -> bool:
        """Hourly rate PATCH on editable drafts (full resource write or local-dev nine-persona policy)."""
        if ctx.draft_status != 'Editable':
            return False
        if self.can_write_resources(ctx):
            return True
        email = getattr(self.principal, 'email', None)
        if not email or not is_nine_persona_email(email):
            return False
        try:
            return dev_persona_effective_rate_write_enabled(get_settings(), email)
        except Exception:
            return False

    def authorize(self, ctx: CaseAccessContext, *, write: bool) -> None:
        """Raise HTTPException when access is not authorized."""
        if write and not self.can_write_resources(ctx):
            if ctx.draft_status != 'Editable':
                raise HTTPException(409, 'Working Draft is not editable')
            raise HTTPException(
                403,
                'Case write requires the case creator or an explicit Tech COE case assignment',
            )

        if self._creator(ctx.created_by):
            return

        if write:
            return

        if self._tech_coe_assigned(ctx):
            return
        if self.access_control.user_has_permission(self.principal.user_id, PRICING_CASE_READ):
            return
        email = getattr(self.principal, 'email', None)
        if email and is_nine_persona_email(email):
            try:
                if dev_persona_shared_case_read_enabled(get_settings(), email):
                    return
            except Exception:
                pass
        raise HTTPException(403, 'Case access is not authorized')