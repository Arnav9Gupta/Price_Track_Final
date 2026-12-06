"""Business V1 capture: validate-before-persist and abandon incomplete provisionals."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.repositories.versions import VersionRepository
from price_track.services.approval_submission import ApprovalSubmissionService
from price_track.services.version_abandon import SESSION_CONTEXT_KEY


def _result(*, scalar=None, scalar_one=None):
    row = MagicMock()
    row.scalar.return_value = scalar
    row.scalar_one.return_value = scalar_one
    return row


def test_allocate_capture_version_number_uses_v1_when_no_business_version():
    session = MagicMock()
    session.execute.side_effect = [
        _result(scalar=None),
        _result(scalar_one=0),
    ]
    repo = VersionRepository(session)
    assert repo.allocate_capture_version_number(uuid4()) == 1


def test_allocate_capture_version_number_uses_next_when_business_version_exists():
    session = MagicMock()
    session.execute.side_effect = [
        _result(scalar=1),
        _result(scalar_one=2),
    ]
    repo = VersionRepository(session)
    assert repo.allocate_capture_version_number(uuid4()) == 2


def test_pre_capture_financial_blocks_before_version_persist():
    case_id = uuid4()
    draft_id = uuid4()
    session = MagicMock()
    svc = ApprovalSubmissionService(session, SimpleNamespace(user_id=uuid4()))
    state = {'draft': {'saved_revision': 'a' * 64, 'saved_at': '2026-01-01'}}
    with patch(
        'price_track.services.approval_submission._financial_preview_dict_for_submit_preview',
        return_value=None,
    ):
        with pytest.raises(HTTPException) as err:
            svc._pre_capture_financial(case_id, draft_id, state)
    assert err.value.status_code == 409


def test_ensure_provisional_raises_without_p3_when_orphan_blocks_v1():
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'b' * 64
    session = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = None
    svc = ApprovalSubmissionService(session, SimpleNamespace(user_id=uuid4()))
    with patch(
        'price_track.services.approval_submission.find_abandonable_provisional_rows',
        return_value=[{'version_id': str(uuid4()), 'version_number': 1}],
    ), patch(
        'price_track.services.approval_submission.abandon_provisional_contract',
        return_value=False,
    ):
        with pytest.raises(HTTPException) as err:
            svc._ensure_provisional_version(case_id, draft_id, revision, {'draft': {}})
    assert err.value.status_code == 409
    assert 'P3' in str(err.value.detail)


def test_abandon_contract_key_documented():
    assert SESSION_CONTEXT_KEY == 'pt_allow_provisional_abandon'


def test_abandon_requires_sp_when_contract_active(monkeypatch):
    from price_track.services import version_abandon as va

    case_id = uuid4()
    draft_id = uuid4()
    version_id = str(uuid4())
    session = MagicMock()
    monkeypatch.setattr(va, 'abandon_provisional_contract', lambda s: True)
    monkeypatch.setattr(va, '_sql_object_exists', lambda s, n, t: t != 'P')
    with pytest.raises(RuntimeError, match='stored procedure'):
        va.abandon_unsubmitted_provisional(
            session,
            case_id=case_id,
            draft_id=draft_id,
            version_id=version_id,
        )