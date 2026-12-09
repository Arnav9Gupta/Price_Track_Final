from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.services.hr_employee_cost import HrEmployeeCostService


class _Repo:
    def __init__(self, events, actor_id):
        self._events = events
        self.inserted = []
        self.actor_id = actor_id

    def events_ok(self):
        return True

    def list_events(self, case_id):
        return self._events

    def insert_snapshot(self, case_id, actor_id, payload):
        self.inserted.append(payload)

    def user_display(self, user_id):
        return 'HR SPOC 1' if user_id else None


def test_hr_save_rejects_unassigned_actor():
    actor = uuid4()
    other = uuid4()
    events = [
        {
            'request_id': str(uuid4()),
            'status': 'Assigned',
            'assigned_hr_user_id': str(other),
            'employees': [],
        },
    ]
    svc = HrEmployeeCostService(SimpleNamespace(), SimpleNamespace(user_id=actor))
    svc.repo = _Repo(events, actor)
    svc.resources = SimpleNamespace(scope=lambda _cid: None)
    with pytest.raises(HTTPException) as exc:
        svc.save_draft(uuid4(), {'employees': []})
    assert exc.value.status_code == 403


def test_hr_save_allows_assigned_actor():
    actor = uuid4()
    events = [
        {
            'request_id': str(uuid4()),
            'status': 'Assigned',
            'assigned_hr_user_id': str(actor),
            'employees': [{'line_id': '1', 'response_status': 'Pending'}],
        },
    ]
    repo = _Repo(events, actor)
    svc = HrEmployeeCostService(SimpleNamespace(), SimpleNamespace(user_id=actor))
    svc.repo = repo
    svc.resources = SimpleNamespace(scope=lambda _cid: None)
    svc.notifications = SimpleNamespace(schema_ok=lambda: False)
    result = svc.save_draft(uuid4(), {'employees': repo._events[0]['employees'], 'hr_comments': 'note'})
    assert result['saved'] is True
    assert repo.inserted[-1]['status'] == 'Draft'