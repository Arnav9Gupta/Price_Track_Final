"""Governance reviewer resolution for approval_step persistence."""
from types import SimpleNamespace
from uuid import UUID, uuid4

from price_track.config import Settings
from price_track.services.approval_reviewer_resolution import (
    governance_role_to_assignment_role,
    resolve_submission_reviewer_user_id,
    reviewer_resolution_blockers,
)


def _dev_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env='development',
        sql_server_host='localhost',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
        price_track_auth_method='windows',
        project_track_auth_method='windows',
    )


def _persona_policy_disabled_settings() -> Settings:
    """PriceTrack_Dev shape but local_dev_persona_policy_active(settings) is false."""
    return Settings(
        _env_file=None,
        app_env='development',
        sql_server_host='localhost',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
        price_track_auth_method='windows',
        project_track_auth_method='windows',
        allow_remote_sql_server=True,
    )


class Session:
    def __init__(self, *, assignment_ids=None, auth_active=None, user_roles=None, persona_id=None):
        self.assignment_ids = assignment_ids or []
        self.auth_active = auth_active or set()
        self.user_roles = user_roles or set()
        self.persona_id = persona_id
        self.decide_seeded = False

    def scalar(self, sql, params=None):
        return self.execute(sql, params).scalar()

    def execute(self, sql, params=None):
        text_sql = str(sql)
        params = params or {}

        if 'access_permission' in text_sql and 'pricing:approval:decide' in text_sql:
            return SimpleNamespace(scalar=lambda: 1 if self.decide_seeded else None)

        if 'case_assignment' in text_sql and 'ORDER BY' in text_sql:
            ids = [str(x) for x in self.assignment_ids]

            class _Scalars:
                def all(self_nonlocal):
                    return ids

            return SimpleNamespace(scalars=lambda: _Scalars())

        if 'dbo.auth_users' in text_sql and 'LOWER(email)' in text_sql:
            return SimpleNamespace(scalar=lambda: str(self.persona_id) if self.persona_id else None)

        if 'dbo.auth_users' in text_sql and 'id=:id' in text_sql.replace(' ', ''):
            uid = str(params.get('id', '')).lower()
            return SimpleNamespace(scalar=lambda: 1 if uid in self.auth_active else None)

        if 'dbo.user_roles' in text_sql:
            def _match():
                uid = str(params.get('uid', '')).lower()
                roles = [str(params[k]) for k in params if str(k).startswith('r')]
                for role in roles:
                    if (uid, role) in self.user_roles:
                        return 1
                return None

            return SimpleNamespace(scalar=_match)

        if 'user_has_permission' in text_sql or 'access_role_permission' in text_sql:
            return SimpleNamespace(scalar_one=lambda: 0)

        return SimpleNamespace(scalar=lambda: None, scalar_one=lambda: 0)


def test_governance_role_maps_to_case_assignment_role():
    assert governance_role_to_assignment_role('bu_head') == 'BU Head'
    assert governance_role_to_assignment_role('sales_lead') == 'Sales'


def test_stale_assignment_without_auth_blocks_production_persona_fallback():
    case_id = uuid4()
    stale = uuid4()
    session = Session(assignment_ids=[stale])
    blockers = reviewer_resolution_blockers(
        session,
        case_id,
        'sales_lead',
        settings=_persona_policy_disabled_settings(),
    )
    assert blockers
    assert resolve_submission_reviewer_user_id(
        session,
        case_id,
        'sales_lead',
        settings=_persona_policy_disabled_settings(),
    ) is None


def test_valid_assignment_returns_active_authorized_reviewer():
    case_id = uuid4()
    user_id = uuid4()
    session = Session(
        assignment_ids=[user_id],
        auth_active={str(user_id).lower()},
        user_roles={(str(user_id).lower(), 'sales')},
    )
    assert reviewer_resolution_blockers(session, case_id, 'sales_lead', settings=_dev_settings()) == []
    resolved = resolve_submission_reviewer_user_id(
        session,
        case_id,
        'sales_lead',
        settings=_dev_settings(),
    )
    assert resolved == user_id


def test_ambiguous_eligible_assignments_block():
    case_id = uuid4()
    u1, u2 = uuid4(), uuid4()
    session = Session(
        assignment_ids=[u1, u2],
        auth_active={str(u1).lower(), str(u2).lower()},
        user_roles={(str(u1).lower(), 'sales'), (str(u2).lower(), 'sales')},
    )
    blockers = reviewer_resolution_blockers(session, case_id, 'sales_lead', settings=_dev_settings())
    assert any('Multiple eligible' in b for b in blockers)
    assert resolve_submission_reviewer_user_id(session, case_id, 'sales_lead', settings=_dev_settings()) is None


def test_local_dev_persona_fallback_when_no_valid_assignment():
    case_id = uuid4()
    persona = uuid4()
    session = Session(persona_id=persona)
    resolved = resolve_submission_reviewer_user_id(
        session,
        case_id,
        'sales_lead',
        settings=_dev_settings(),
    )
    assert resolved == persona