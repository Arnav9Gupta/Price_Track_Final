"""Route-scoped workflow notifications for Step 6G approvals."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text

from price_track.repositories.notifications import NotificationRepository
from price_track.security.case_permissions import (
    CLIENT_PARTNER_ASSIGNMENT_ROLE,
    TECH_COE_ASSIGNMENT_ROLE,
)
from price_track.services.notification_messages import (
    transition_slug_for_workflow_status,
    workflow_dedupe_key,
)


class ApprovalWorkflowNotifier:
    def __init__(self, session):
        self.session = session
        self.notifications = NotificationRepository(session)

    def _assignees(self, case_id: UUID) -> dict[str, UUID | None]:
        rows = self.session.execute(
            text(
                '''SELECT assignment_role, user_id FROM pt.case_assignment WHERE case_id=:c''',
            ),
            {'c': str(case_id)},
        ).mappings().all()
        out: dict[str, UUID | None] = {
            'tech_coe': None,
            'client_partner': None,
        }
        for row in rows:
            role = str(row.get('assignment_role') or '')
            uid = row.get('user_id')
            if uid is None:
                continue
            parsed = UUID(str(uid))
            if role == TECH_COE_ASSIGNMENT_ROLE:
                out['tech_coe'] = parsed
            elif role == CLIENT_PARTNER_ASSIGNMENT_ROLE:
                out['client_partner'] = parsed
        return out

    def _route_reviewers(self, approval_request_id: UUID) -> list[UUID]:
        rows = self.session.execute(
            text(
                '''SELECT reviewer_user_id FROM pt.approval_step
                   WHERE approval_request_id=:r AND reviewer_user_id IS NOT NULL
                   ORDER BY sequence_number''',
            ),
            {'r': str(approval_request_id)},
        ).scalars().all()
        seen: set[str] = set()
        ordered: list[UUID] = []
        for raw in rows:
            key = str(raw).lower()
            if key in seen:
                continue
            seen.add(key)
            ordered.append(UUID(str(raw)))
        return ordered

    def notify_workflow_progress(
        self,
        *,
        case_id: UUID,
        approval_request_id: UUID,
        version_id: UUID,
        workflow_status: str,
        include_all_route_participants: bool = True,
    ) -> int:
        if not self.notifications.schema_ok():
            return 0
        assignees = self._assignees(case_id)
        recipients: list[UUID] = []
        if assignees.get('tech_coe'):
            recipients.append(assignees['tech_coe'])
        if assignees.get('client_partner'):
            recipients.append(assignees['client_partner'])
        route_ids = self._route_reviewers(approval_request_id)
        for uid in route_ids:
            if uid not in recipients:
                recipients.append(uid)
        if not include_all_route_participants and route_ids:
            active_id = route_ids[0]
            keep = {assignees.get('tech_coe'), assignees.get('client_partner'), active_id}
            recipients = [u for u in recipients if u in keep]

        transition = transition_slug_for_workflow_status(workflow_status)
        sent = 0
        for recipient in recipients:
            dedupe = workflow_dedupe_key(
                approval_request_id=str(approval_request_id),
                transition=transition,
                recipient_user_id=str(recipient),
            )
            event_id = self.notifications.insert_workflow_progress(
                case_id=case_id,
                version_id=version_id,
                recipient_user_id=recipient,
                dedupe_key=dedupe,
            )
            if event_id:
                sent += 1
        return sent