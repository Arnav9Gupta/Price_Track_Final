"""Governance reviewer resolution for approval_step persistence."""
from types import SimpleNamespace
from uuid import uuid4

from price_track.config import Settings
from price_track.services.approval_reviewer_resolution import (
    governance_role_to_assignment_role,
    resolve_submission_reviewer_user_id,
)


def test_governance_role_maps_to_case_assignment_role():
    assert governance_role_to_assignment_role('bu_head') == 'BU Head'
    assert governance_role_to_assignment_role('sales_lead') == 'Sales'


def test_resolve_prefers_case_assignment_over_persona():
    case_id = uuid4()
    user_id = uuid4()

    class Session:
        def __init__(self):
            self.calls = 0

        def execute(self, sql, params=None):
            text_sql = str(sql)
            if 'case_assignment' in text_sql:
                return SimpleNamespace(scalar=lambda: str(user_id))
            return SimpleNamespace(scalar=lambda: None)

    settings = Settings(
        _env_file=None,
        app_env='development',
        sql_server_host='localhost',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
        price_track_auth_method='windows',
        project_track_auth_method='windows',
    )
    resolved = resolve_submission_reviewer_user_id(
        Session(),
        case_id,
        'bu_head',
        settings=settings,
    )
    assert resolved == user_id