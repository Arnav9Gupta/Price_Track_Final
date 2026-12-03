"""Approval step locking rejects duplicate decisions (concurrency guard)."""
import uuid
from unittest.mock import MagicMock

import pytest

from price_track.repositories.approval_writes import ApprovalWriteRepository


def _mappings_first(value):
    m = MagicMock()
    m.mappings.return_value.first.return_value = value
    return m


def test_lock_step_returns_row_when_eligible():
    session = MagicMock()
    sid = uuid.uuid4()
    rid = uuid.uuid4()
    actor = uuid.uuid4()
    expected = {
        'step_id': str(sid),
        'status': 'Pending',
        'reviewer_user_id': str(actor),
        'sequence_number': 1,
        'request_status': 'Pending',
        'approval_request_id': str(rid),
    }
    session.execute.return_value = _mappings_first(expected)
    session.scalar.return_value = None
    repo = ApprovalWriteRepository(session)
    row = repo.lock_step_for_decision(step_id=sid, approval_request_id=rid, actor_id=actor)
    assert row['sequence_number'] == 1


def test_lock_step_rejects_non_assigned_reviewer():
    session = MagicMock()
    sid = uuid.uuid4()
    rid = uuid.uuid4()
    actor = uuid.uuid4()
    session.execute.side_effect = [
        _mappings_first(
            {
                'step_id': str(sid),
                'status': 'Pending',
                'reviewer_user_id': str(uuid.uuid4()),
                'sequence_number': 1,
                'request_status': 'Pending',
                'approval_request_id': str(rid),
            },
        ),
    ]
    repo = ApprovalWriteRepository(session)
    with pytest.raises(RuntimeError, match='not the assigned reviewer'):
        repo.lock_step_for_decision(step_id=sid, approval_request_id=rid, actor_id=actor)


def test_lock_step_raises_when_decision_already_recorded():
    session = MagicMock()
    sid = uuid.uuid4()
    rid = uuid.uuid4()
    actor = uuid.uuid4()
    session.execute.side_effect = [
        _mappings_first(
            {
                'step_id': str(sid),
                'status': 'Pending',
                'reviewer_user_id': str(actor),
                'sequence_number': 1,
                'request_status': 'Pending',
                'approval_request_id': str(rid),
            },
        ),
        1,  # decision already exists
    ]
    repo = ApprovalWriteRepository(session)
    with pytest.raises(RuntimeError, match='already recorded'):
        repo.lock_step_for_decision(step_id=sid, approval_request_id=rid, actor_id=actor)