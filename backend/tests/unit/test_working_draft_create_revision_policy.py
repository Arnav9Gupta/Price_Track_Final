"""Rework cases require explicit create-revision, not generic reopen."""
from uuid import uuid4

import price_track.services.working_draft_revise as working_draft_revise
from price_track.services.working_draft_revise import WorkingDraftReviseService

working_draft_revise.price_transaction = lambda session: __import__('contextlib').contextmanager(lambda: (yield session))()


def test_reopen_blocked_on_rework_required():
    svc = WorkingDraftReviseService(object(), object(), cases=type('C', (), {'get': lambda _s, _c: {'case_status': 'Rework Required'}})())
    svc.approvals = type('A', (), {'latest_request_status': lambda _s, _c: 'ChangesRequested'})()
    permitted, reason = svc.reopen_policy(uuid4(), {'draft_status': 'Locked', 'created_by': uuid4(), 'draft_id': uuid4()})
    assert permitted is False
    assert 'explicit revised draft' in (reason or '').casefold()