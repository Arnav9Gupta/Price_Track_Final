import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from price_track.repositories.financial_access import FinancialAccessRepository
from price_track.security.case_permissions import FINANCIAL_VIEW_ROLE, PRICING_FINANCIAL_VIEW
from price_track.policies.local_dev_nine_personas import (
    hr_demo_financial_view_allowed,
    is_nine_persona_email,
)


class _AccessStub:
    def __init__(self, has_permission: bool = False):
        self._has_permission = has_permission

    def user_has_permission(self, _uid, _key):
        return self._has_permission


@pytest.fixture(autouse=True)
def _financial_access_test_settings(settings):
    with patch('price_track.repositories.financial_access.get_settings', return_value=settings):
        yield


def _repo(*, role_count: int = 0, has_permission: bool = False):
    session = MagicMock()
    session.execute.return_value.scalar_one.return_value = role_count
    session.execute.return_value.scalar_one_or_none.return_value = None
    repo = FinancialAccessRepository(session)
    repo.access = _AccessStub(has_permission)
    return repo


def test_hr_email_without_grant_denied():
    repo = _repo(role_count=0)
    uid = uuid4()
    assert repo.user_can_view_costs(uid, email='hr.spoc1@example.com') is False


def test_hr_email_with_financial_view_role_allowed():
    repo = _repo(role_count=1)
    uid = uuid4()
    assert repo.user_can_view_costs(uid, email='hr.spoc1@example.com') is True


def test_non_hr_without_grant_denied():
    repo = _repo(role_count=0)
    uid = uuid4()
    assert repo.user_can_view_costs(uid, email='aarav.rao@example.com') is False


def test_canonical_permission_key_default():
    repo = FinancialAccessRepository(
        SimpleNamespace(
            execute=lambda *_a, **_k: SimpleNamespace(scalar_one_or_none=lambda: None),
            scalar=lambda *_a, **_k: None,
        )
    )
    assert repo.canonical_permission_key() == PRICING_FINANCIAL_VIEW
    assert FINANCIAL_VIEW_ROLE == 'financial_view'


def test_hr_demo_financial_exception_limited_to_roster(settings):
    assert is_nine_persona_email('hr.spoc1@example.com')
    assert not is_nine_persona_email('hr.other@contoso.com')
    assert hr_demo_financial_view_allowed(settings, 'hr.spoc1@example.com')
    assert not hr_demo_financial_view_allowed(settings, 'hr.other@contoso.com')


def test_hr_with_grant_denied_when_not_price_track_dev(settings):
    from price_track.config import Settings

    prod_like = Settings.model_construct(
        app_env='development',
        sql_server_host='localhost',
        price_track_database='ProductionPricing',
        project_track_database='sandbox_project-track',
        allow_remote_sql_server=False,
    )
    with patch('price_track.repositories.financial_access.get_settings', return_value=prod_like):
        repo = _repo(role_count=1)
        assert repo.user_can_view_costs(uuid4(), email='hr.spoc1@example.com') is False


def test_set_financial_view_grant_hr_nine_persona_allowed(settings):
    uid = uuid4()
    actor = uuid4()
    session = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = {'email': 'hr.spoc1@example.com'}
    session.execute.return_value.scalar_one.return_value = 0
    session.connection.return_value.dialect.name = 'sqlite'
    repo = FinancialAccessRepository(session)
    repo.access = _AccessStub(False)
    repo.set_financial_view(uid, granted=True, actor_id=actor)


def test_set_financial_view_revoke_hr_allowed(settings):
    uid = uuid4()
    actor = uuid4()
    session = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = {'email': 'hr.spoc1@example.com'}
    session.execute.return_value.scalar_one.return_value = 1
    session.connection.return_value.dialect.name = 'sqlite'
    repo = FinancialAccessRepository(session)
    repo.access = _AccessStub(has_permission=True)
    previous = repo.set_financial_view(uid, granted=False, actor_id=actor)
    assert previous is True