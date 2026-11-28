"""ApprovalService write endpoints remain blocked with mocked reads."""
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.repositories.approvals import UnverifiedApprovalWriteRepository
from price_track.services.approvals import ApprovalService


class FakeSession:
    @contextmanager
    def begin(self):
        yield self

    def execute(self, *args, **kwargs):
        class R:
            def mappings(self):
                return self
            def first(self):
                return None
            def all(self):
                return []
            def __iter__(self):
                return iter([])
        return R()


class FakeScope:
    def scope(self, case_id, write=False):
        return uuid4()


class FakeScenarios:
    def current_state(self, draft_id):
        return {
            'draft': {'saved_revision': 'a', 'saved_at': None},
            'resources': [],
            'costs': [],
            'catalog': [],
        }


class FakeGovernance:
    def effective_versions(self):
        return [object()]


@pytest.fixture
def svc():
    principal = SimpleNamespace(user_id=uuid4())
    service = ApprovalService(FakeSession(), principal, UnverifiedApprovalWriteRepository())
    service.scope = FakeScope()
    service.scenarios = FakeScenarios()
    service.governance = FakeGovernance()
    service.read = SimpleNamespace(
        latest_version_for_draft=lambda *a: None,
        financial_result=lambda *a: None,
        history=lambda *a: [],
        request_detail=lambda *a: None,
        pending_for_actor=lambda *a: [],
    )
    return service


def test_blocked_submit_returns_409(svc):
    with pytest.raises(HTTPException) as err:
        svc.blocked_action(uuid4(), 'submit')
    assert err.value.status_code == 409
    assert err.value.detail['persistence'] == 'blocked-unverified-contract'


def test_write_repository_is_not_implemented():
    repo = UnverifiedApprovalWriteRepository()
    with pytest.raises(NotImplementedError):
        repo.create_submission(version_id=uuid4(), governance_version_id=uuid4(),
                               actor_id=uuid4(), route_snapshot='{}')