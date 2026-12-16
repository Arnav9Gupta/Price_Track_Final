"""Resolve governance approver_role_key to dbo.auth_users.id for submission persistence."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text

from price_track.config import Settings
from price_track.policies.local_dev_nine_personas import local_dev_persona_policy_active
from price_track.repositories.access_control import AccessControlRepository
from price_track.security.case_permissions import (
    BU_HEAD_ASSIGNMENT_ROLE,
    PRICING_APPROVAL_DECIDE,
    SALES_ASSIGNMENT_ROLE,
)
from price_track.services.approval_workflow_labels import normalize_role_key


def _persona_email_for_governance_role(role_key: str) -> str | None:
    key = normalize_role_key(role_key)
    return {
        'sales_lead': 'sales.lead@example.com',
        'bu_head': 'neha.kapoor@example.com',
        'evp': 'evp@example.com',
    }.get(key)


def _user_id_for_email(session, email: str) -> UUID | None:
    row = session.execute(
        text("SELECT id FROM dbo.auth_users WHERE LOWER(email)=:e AND status=N'active'"),
        {'e': email.lower()},
    ).scalar()
    return UUID(str(row)) if row else None


def _active_auth_user_id(session, user_id: UUID) -> bool:
    return bool(
        session.scalar(
            text("SELECT 1 FROM dbo.auth_users WHERE id=:id AND status=N'active'"),
            {'id': str(user_id)},
        ),
    )


def governance_access_roles(governance_role_key: str) -> tuple[str, ...]:
    """Map governance approver_role_key to dbo.user_roles.role candidates (PriceTrack_Dev contract)."""
    rk = normalize_role_key(governance_role_key)
    if rk == 'sales_lead':
        return ('sales', 'sales_lead', 'reviewer')
    if rk == 'bu_head':
        return ('bu_head', 'reviewer')
    if rk == 'evp':
        return ('evp', 'reviewer')
    return ()


def governance_role_to_assignment_role(role_key: str) -> str | None:
    key = normalize_role_key(role_key)
    if key == 'bu_head':
        return BU_HEAD_ASSIGNMENT_ROLE
    if key == 'sales_lead':
        return SALES_ASSIGNMENT_ROLE
    return None


def _user_has_governance_access_role(session, user_id: UUID, governance_role_key: str) -> bool:
    roles = governance_access_roles(governance_role_key)
    if not roles:
        return False
    placeholders = ', '.join(f':r{i}' for i in range(len(roles)))
    params: dict[str, object] = {'uid': str(user_id)}
    params.update({f'r{i}': roles[i] for i in range(len(roles))})
    return bool(
        session.scalar(
            text(
                f'''
                SELECT 1 FROM dbo.user_roles
                WHERE user_id = :uid AND is_active = 1 AND role IN ({placeholders})
                ''',
            ),
            params,
        ),
    )


def _approval_decide_permission_seeded(session) -> bool:
    return bool(
        session.scalar(
            text('SELECT 1 FROM dbo.access_permission WHERE permission_key = :perm'),
            {'perm': PRICING_APPROVAL_DECIDE},
        ),
    )


def _user_authorized_reviewer(session, user_id: UUID, governance_role_key: str) -> bool:
    if not _active_auth_user_id(session, user_id):
        return False
    if not _user_has_governance_access_role(session, user_id, governance_role_key):
        return False
    if _approval_decide_permission_seeded(session):
        return AccessControlRepository(session).user_has_permission(user_id, PRICING_APPROVAL_DECIDE)
    return True


def _case_assignment_user_ids(session, case_id: UUID, assignment_role: str) -> list[UUID]:
    rows = session.execute(
        text(
            '''
            SELECT user_id
            FROM pt.case_assignment
            WHERE case_id = :c AND assignment_role = :role
            ORDER BY user_id
            ''',
        ),
        {'c': str(case_id), 'role': assignment_role},
    ).scalars().all()
    out: list[UUID] = []
    seen: set[str] = set()
    for raw in rows:
        key = str(raw).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(UUID(str(raw)))
    return out


def reviewer_resolution_blockers(
    session,
    case_id: UUID,
    role_key: str,
    *,
    settings: Settings,
) -> list[str]:
    """
    Explain why a reviewer cannot be resolved. Empty list means resolve_submission_reviewer_user_id may succeed.
    """
    governance_role = normalize_role_key(role_key)
    assignment_role = governance_role_to_assignment_role(role_key)
    blockers: list[str] = []
    if assignment_role:
        assigned_ids = _case_assignment_user_ids(session, case_id, assignment_role)
        eligible = [uid for uid in assigned_ids if _user_authorized_reviewer(session, uid, governance_role)]
        if len(eligible) > 1:
            blockers.append(
                f'Multiple eligible {assignment_role} reviewers are assigned on this case; resolve assignments',
            )
            return blockers
        if len(eligible) == 1:
            return []
        if assigned_ids:
            blockers.append(
                f'Case assignment for {assignment_role!r} references missing, inactive, or unauthorized users',
            )
            if not local_dev_persona_policy_active(settings):
                return blockers

    if local_dev_persona_policy_active(settings):
        email = _persona_email_for_governance_role(role_key)
        if email and _user_id_for_email(session, email):
            return []
    if not blockers:
        blockers.append(
            f'No active reviewer user resolved for governance role {role_key!r} '
            '(assign pt.case_assignment or verify dbo.auth_users for local personas)',
        )
    return blockers


def resolve_submission_reviewer_user_id(
    session,
    case_id: UUID,
    role_key: str,
    *,
    settings: Settings,
) -> UUID | None:
    """
    PriceTrack_Dev: validated pt.case_assignment (dbo.auth_users.id) before persona roster fallback.
    Persona email fallback runs only under local_dev_persona_policy_active(settings).
    """
    if reviewer_resolution_blockers(session, case_id, role_key, settings=settings):
        return None

    assignment_role = governance_role_to_assignment_role(role_key)
    governance_role = normalize_role_key(role_key)
    if assignment_role:
        assigned_ids = _case_assignment_user_ids(session, case_id, assignment_role)
        eligible = [uid for uid in assigned_ids if _user_authorized_reviewer(session, uid, governance_role)]
        if len(eligible) == 1:
            return eligible[0]

    if local_dev_persona_policy_active(settings):
        email = _persona_email_for_governance_role(role_key)
        if email:
            return _user_id_for_email(session, email)
    return None