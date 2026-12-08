"""HR employee cost request workspace — assignment-gated writes."""
from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException

from price_track.repositories.hr_employee_cost import HrEmployeeCostRepository
from price_track.repositories.notifications import NotificationRepository
from price_track.services.resources import ResourceService

ACTIVE_STATUSES = frozenset({'Assigned', 'Draft', 'DetailsPartial'})


class HrEmployeeCostService:
    def __init__(self, session, principal):
        self.session = session
        self.principal = principal
        self.repo = HrEmployeeCostRepository(session)
        self.notifications = NotificationRepository(session)
        self.resources = ResourceService(session, principal)

    def _scope(self, case_id: UUID) -> None:
        self.resources.scope(case_id)

    def _latest_request(self, events: list[dict]) -> dict | None:
        if not events:
            return None
        return events[-1]

    def _history(self, events: list[dict]) -> list[dict]:
        if len(events) <= 1:
            return []
        return [
            {
                'request_id': e.get('request_id'),
                'status': e.get('status'),
                'updated_at': e.get('updated_at'),
                'submitted_at': e.get('submitted_at'),
                'assigned_hr_user_id': e.get('assigned_hr_user_id'),
            }
            for e in events[:-1]
            if e.get('status') in ('Submitted', 'Cancelled', 'Superseded')
        ]

    def get_workspace(self, case_id: UUID) -> dict:
        self._scope(case_id)
        events = self.repo.list_events(case_id)
        active = self._latest_request(events)
        actor = str(self.principal.user_id)
        can_edit = False
        if active and str(active.get('assigned_hr_user_id', '')).lower() == actor.lower():
            status = str(active.get('status') or '')
            can_edit = status in ACTIVE_STATUSES
        employees = active.get('employees') if active else []
        if not isinstance(employees, list):
            employees = []
        provided = sum(1 for row in employees if row.get('response_status') == 'Provided')
        pending = sum(1 for row in employees if row.get('response_status') not in ('Provided', 'Waived'))
        return {
            'schema_ok': self.repo.events_ok(),
            'has_active_request': active is not None and str(active.get('status')) in ACTIVE_STATUSES | {'Submitted'},
            'can_edit': can_edit,
            'request': self._public_request(active, case_id),
            'summary': {
                'requested_employees': len(employees) if active else 0,
                'details_provided': provided if active else 0,
                'pending_details': pending if active else 0,
            },
            'history': self._history(events),
        }

    def _public_request(self, active: dict | None, case_id: UUID) -> dict | None:
        if not active:
            return None
        req_by = active.get('requested_by_user_id')
        assigned = active.get('assigned_hr_user_id')
        return {
            'request_id': active.get('request_id'),
            'case_id': str(case_id),
            'status': active.get('status'),
            'proposal_number': active.get('proposal_number'),
            'requested_by': self.repo.user_display(req_by) or active.get('requested_by_name'),
            'assigned_hr_spoc': self.repo.user_display(assigned) or active.get('assigned_hr_name'),
            'assigned_hr_user_id': assigned,
            'employees': active.get('employees') or [],
            'hr_comments': active.get('hr_comments') or '',
            'documents': active.get('documents') or [],
            'tracker': active.get('tracker') or self._default_tracker(active),
        }

    def _default_tracker(self, active: dict) -> dict:
        status = str(active.get('status') or '')
        return {
            'request_raised': True,
            'assigned_hr': bool(active.get('assigned_hr_user_id')),
            'details_provided': status in ('DetailsPartial', 'Submitted'),
        }

    def save_draft(self, case_id: UUID, body: dict) -> dict:
        self._scope(case_id)
        events = self.repo.list_events(case_id)
        active = self._latest_request(events)
        if not active:
            raise HTTPException(404, 'No employee cost request exists for this case')
        if str(active.get('assigned_hr_user_id', '')).lower() != str(self.principal.user_id).lower():
            raise HTTPException(403, 'This request is not assigned to you')
        if str(active.get('status')) not in ACTIVE_STATUSES:
            raise HTTPException(409, 'Request is not open for editing')
        next_payload = dict(active)
        next_payload.pop('_event_id', None)
        next_payload.pop('_occurred_at', None)
        next_payload.pop('_actor_user_id', None)
        next_payload['employees'] = body.get('employees') or next_payload.get('employees') or []
        next_payload['hr_comments'] = body.get('hr_comments', next_payload.get('hr_comments'))
        next_payload['documents'] = body.get('documents', next_payload.get('documents'))
        next_payload['status'] = 'Draft'
        next_payload['tracker'] = {
            'request_raised': True,
            'assigned_hr': True,
            'details_provided': any(
                e.get('response_status') == 'Provided' for e in next_payload['employees'] if isinstance(e, dict)
            ),
        }
        self.repo.insert_snapshot(case_id, self.principal.user_id, next_payload)
        return {'saved': True, 'status': 'Draft'}

    def submit_details(self, case_id: UUID, body: dict) -> dict:
        self._scope(case_id)
        events = self.repo.list_events(case_id)
        active = self._latest_request(events)
        if not active:
            raise HTTPException(404, 'No employee cost request exists for this case')
        if str(active.get('assigned_hr_user_id', '')).lower() != str(self.principal.user_id).lower():
            raise HTTPException(403, 'This request is not assigned to you')
        if str(active.get('status')) not in ACTIVE_STATUSES:
            raise HTTPException(409, 'Request is not open for submission')
        employees = body.get('employees') or active.get('employees') or []
        next_payload = dict(active)
        for key in ('_event_id', '_occurred_at', '_actor_user_id'):
            next_payload.pop(key, None)
        next_payload['employees'] = employees
        next_payload['hr_comments'] = body.get('hr_comments', next_payload.get('hr_comments'))
        next_payload['documents'] = body.get('documents', next_payload.get('documents'))
        next_payload['status'] = 'Submitted'
        from datetime import datetime, timezone

        next_payload['submitted_at'] = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        next_payload['tracker'] = {'request_raised': True, 'assigned_hr': True, 'details_provided': True}
        self.repo.insert_snapshot(case_id, self.principal.user_id, next_payload)
        requester = active.get('requested_by_user_id')
        if requester and self.notifications.schema_ok():
            self.notifications.insert_in_app(
                case_id=case_id,
                version_id=None,
                event_type='HrEmployeeCostSubmitted',
                dedupe_key=f'hr-cost-submitted::{active.get("request_id")}',
                recipient_user_id=UUID(str(requester)),
            )
        return {'submitted': True, 'status': 'Submitted'}