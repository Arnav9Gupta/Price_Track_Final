"""AgreementService write endpoints remain blocked with mocked reads."""
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.api.v1.agreements import ClientResponse
from price_track.repositories.agreements import UnverifiedAgreementWriteRepository
from price_track.services.agreements import AgreementService


class FakeSession:
    @contextmanager
    def begin(self):
        yield self


class FakeScope:
    def scope(self, case_id, write=False):
        return None


@pytest.fixture
def svc():
    principal = SimpleNamespace(user_id=uuid4())
    service = AgreementService(FakeSession(), principal, UnverifiedAgreementWriteRepository())
    service.scope = FakeScope()
    service.read = SimpleNamespace(
        version_header=lambda *a: {'version_status': 'Draft', 'version_id': 'v1'},
        approval_complete=lambda *a: False,
    )
    return service


def test_finalize_stays_blocked(svc):
    with pytest.raises(HTTPException) as err:
        svc.finalize(uuid4(), uuid4())
    assert err.value.status_code == 409
    assert err.value.detail['persistence'] == 'blocked-unverified-contract'


def test_record_stays_blocked(svc):
    with pytest.raises(HTTPException) as err:
        svc.record(uuid4(), uuid4(), ClientResponse(response='Rejected', comments='no'))
    assert err.value.status_code == 409