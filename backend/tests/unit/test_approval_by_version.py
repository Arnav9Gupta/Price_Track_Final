"""Approval reads are bound to pricing version, not latest case request."""
from uuid import uuid4
from unittest.mock import MagicMock, patch

from price_track.repositories.approvals import ApprovalReadRepository
from price_track.services.approvals import ApprovalService


def test_detail_for_version_without_request_returns_empty_shell():
    session = MagicMock()
    principal = MagicMock(user_id=uuid4())
    svc = ApprovalService(session, principal)
    with patch.object(svc, '_scope'), patch.object(svc.read, 'request_id_for_version_number', return_value=None):
        out = svc.detail_for_version(uuid4(), 3)
    assert out['version_number'] == 3
    assert out['request'] is None
    assert out['decisions'] == []


def test_request_id_for_version_number_filters_by_version():
    session = MagicMock()
    rid = uuid4()
    session.execute.return_value.mappings.return_value.first.return_value = {
        'approval_request_id': str(rid),
    }
    repo = ApprovalReadRepository(session)
    out = repo.request_id_for_version_number(uuid4(), 2)
    assert str(out) == str(rid)
    sql = session.execute.call_args[0][0].text
    assert 'version_number' in sql
    assert 'case_id' not in sql.split('FROM pt.approval_request')[0]