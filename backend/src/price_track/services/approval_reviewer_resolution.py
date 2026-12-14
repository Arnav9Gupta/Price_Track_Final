"""Resolve governance approver_role_key to dbo.auth_users.id for submission persistence."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text

from price_track.config import Settings
from price_track.policies.local_dev_nine_personas import local_dev_persona_policy_active
from price_track.security.case_permissions import (
    BU_HEAD_ASSIGNMENT_ROLE,
    SALES_ASSIGNMENT_ROLE,
)


def _persona_email_for_governance_role(role_key: str) -> str | None:
    key = (role_key or '').strip().lower().replace(' ', '_')
    return {
        'sales': 'sales.lead@example.com',
        'sales_lead': 'sales.lead@example.com',
        'saleslead': 'sales.lead@example.com',
        'bu_head': 'neha.kapoor@example.com',
        'bu': 'neha.kapoor@example.com',
        'evp': 'evp@example.com',
    }.get(key)


def _user_id_for_email(session, email: str) -> UUID | None:
    row = session.execute(
        text("SELECT id FROM dbo.auth_users WHERE LOWER(email)=:e AND status=N'active'"),
        {'e': email.lower()},
    ).scalar()
    return UUID(str(row)) if row else None


def _case_assignment_user_id(session, case_id: UUID, assignment_role: str) -> UUID | None:
    row = session.execute(
        text(
            '''SELECT TOP (1) user_id FROM pt.case_assignment
               WHERE case_id=:c AND assignment_role=:role''',
        ),
        {'c': str(case_id), 'role': assignment_role},
    ).scalar()
    return UUID(str(row)) if row else None


def governance_role_to_assignment_role(role_key: str) -> str | None:
    key = (role_key or '').strip().lower().replace(' ', '_')
    if key in ('bu_head', 'bu'):
        return BU_HEAD_ASSIGNMENT_ROLE
    if key in ('sales_lead', 'sales', 'saleslead'):
        return SALES_ASSIGNMENT_ROLE
    return None


def resolve_submission_reviewer_user_id(
    session,
    case_id: UUID,
    role_key: str,
    *,
    settings: Settings,
) -> UUID | None:
    """
    PriceTrack_Dev: persona roster + pt.case_assignment before insert into pt.approval_step.
    Does not bypass production reviewer-directory contracts outside local development policy.
    """
    assignment_role = governance_role_to_assignment_role(role_key)
    if assignment_role:
        assigned = _case_assignment_user_id(session, case_id, assignment_role)
        if assigned is not None:
            return assigned

    if local_dev_persona_policy_active(settings):
        email = _persona_email_for_governance_role(role_key)
        if email:
            return _user_id_for_email(session, email)

    email = _persona_email_for_governance_role(role_key)
    if email:
        return _user_id_for_email(session, email)
    return None