"""Step 6G sequential transition rules (no database)."""
import pytest
from fastapi import HTTPException

from price_track.services.approval_workflow import sequential_transition


def steps():
    return [
        {'sequence_number': 1, 'status': 'Approved'},
        {'sequence_number': 2, 'status': 'Pending'},
        {'sequence_number': 3, 'status': 'Waiting'},
    ]


def test_approve_advances_pending_stage():
    t = sequential_transition(steps(), 2, 'Approve')
    assert t.step_status == 'Approved' and t.request_status == 'Pending' and t.next_sequence == 3


def test_approve_completes_final_stage():
    s = [{'sequence_number': 1, 'status': 'Pending'}]
    t = sequential_transition(s, 1, 'Approve')
    assert t.request_status == 'Approved' and t.next_sequence is None


def test_request_changes_and_reject_terminal():
    t = sequential_transition(steps(), 2, 'Request Changes')
    assert t.request_status == 'ChangesRequested'
    t = sequential_transition(steps(), 2, 'Reject')
    assert t.request_status == 'Rejected'


def test_blocks_out_of_order_stages():
    with pytest.raises(HTTPException) as err:
        sequential_transition(steps(), 3, 'Approve')
    assert err.value.status_code == 409