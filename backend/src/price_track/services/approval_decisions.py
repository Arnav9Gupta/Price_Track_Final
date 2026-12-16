"""Persist sequential approval decisions (Step 6G)."""
from __future__ import annotations

import json
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text

from price_track.db.transactions import price_transaction
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.approvals import ApprovalReadRepository
from price_track.repositories.notifications import NotificationRepository
from price_track.services.approval_commands import DECISION_ACTIONS, assess_decision_blockers
from price_track.services.approval_workflow import sequential_transition
from price_track.services.approval_workflow_labels import workflow_status_for_request
from price_track.services.approval_workflow_notify import ApprovalWorkflowNotifier


class ApprovalDecisionService:
    def __init__(self, session, principal):
        self.session = session
        self.principal = principal
        self.read = ApprovalReadRepository(session)
        self.writes = ApprovalWriteRepository(session)
        self.notifications = NotificationRepository(session)
        self.notifier = ApprovalWorkflowNotifier(session)

    def _load(self, case_id: UUID, request_id: UUID) -> dict:
        detail = self.read.request_detail(case_id, request_id)
        if detail is None:
            raise HTTPException(404, 'Approval request not found in Pricing Case')
        return detail

    def decide(self, case_id: UUID, request_id: UUID, action: str, comments: str | None) -> dict:
        if not self.writes.decision_contract_available():
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'persistence': 'blocked-unverified-contract',
                    'blockers': ['Persisted approval decision transaction is unverified'],
                },
            )
        with price_transaction(self.session):
            detail = self._load(case_id, request_id)
            if str(detail['request'].get('status', '')) != 'Pending':
                raise HTTPException(409, 'Approval request is not actionable')
            contract_ok = self.writes.decision_contract_available()
            blockers = assess_decision_blockers(
                action=action,
                request=detail['request'],
                steps=detail['steps'],
                actor_id=self.principal.user_id,
                decision_payload_comments=comments,
                contract_verified=contract_ok,
            )
            if blockers:
                raise HTTPException(409, {'ready': False, 'blockers': blockers})

            active = next((s for s in detail['steps'] if s.get('status') == 'Pending'), None)
            if active is None:
                raise HTTPException(409, 'No pending approval stage for this request')

            try:
                self.writes.lock_step_for_decision(
                    step_id=UUID(str(active['step_id'])),
                    approval_request_id=request_id,
                    actor_id=self.principal.user_id,
                )
            except RuntimeError as exc:
                raise HTTPException(409, str(exc)) from exc

            transition = sequential_transition(
                detail['steps'],
                int(active['sequence_number']),
                DECISION_ACTIONS[action],
            )
            decision_id = self.writes.record_decision(
                step_id=UUID(str(active['step_id'])),
                actor_id=self.principal.user_id,
                decision=DECISION_ACTIONS[action],
                comments=comments,
            )
            self.writes.update_approval_step_status(
                UUID(str(active['step_id'])),
                transition.step_status,
            )

            version_id = UUID(str(detail['request']['version_id']))

            workflow_status = 'Submitted for approval'
            if transition.request_status == 'Approved' and transition.next_sequence is None:
                self.writes.update_approval_request_status(request_id, 'Approved')
                for step in detail['steps']:
                    if step['sequence_number'] != active['sequence_number'] and step.get('status') == 'Waiting':
                        self.writes.update_approval_step_status(UUID(str(step['step_id'])), 'Locked')
                self.writes.mark_version_approved(version_id=version_id, actor_id=self.principal.user_id)
                self.writes.update_case_status(case_id, 'Approved')
                workflow_status = 'Approved'
            elif transition.request_status == 'ChangesRequested':
                self.writes.update_approval_request_status(request_id, 'ChangesRequested')
                for step in detail['steps']:
                    if step['sequence_number'] != active['sequence_number'] and step.get('status') in (
                        'Waiting',
                        'Pending',
                    ):
                        self.writes.update_approval_step_status(UUID(str(step['step_id'])), 'Locked')
                self.writes.mark_version_returned(version_id=version_id)
                self.writes.update_case_status(case_id, 'Rework Required')
                workflow_status = 'Rework Required'
            elif transition.next_sequence is not None:
                nxt = next(
                    (s for s in detail['steps'] if int(s['sequence_number']) == transition.next_sequence),
                    None,
                )
                if nxt:
                    self.writes.update_approval_step_status(UUID(str(nxt['step_id'])), 'Pending')
                    workflow_status = workflow_status_for_request(
                        'Pending',
                        str(nxt.get('reviewer_role_key') or ''),
                    )
                self.writes.update_approval_request_status(request_id, 'Pending')
                self.writes.update_case_status(case_id, workflow_status)
            elif transition.request_status in {'Rejected'}:
                self.writes.update_approval_request_status(request_id, transition.request_status)
                workflow_status = workflow_status_for_request(transition.request_status, None)

            self.notifier.notify_workflow_progress(
                case_id=case_id,
                approval_request_id=request_id,
                version_id=version_id,
                workflow_status=workflow_status,
                include_all_route_participants=True,
            )

            version_number = self.session.execute(
                text('SELECT version_number FROM pt.pricing_version WHERE version_id=:v'),
                {'v': str(version_id)},
            ).scalar()
            decision_details = {
                'approval_request_id': str(request_id),
                'step_id': str(active['step_id']),
                'decision_id': str(decision_id),
                'decision': DECISION_ACTIONS[action],
                'workflow_status': workflow_status,
                'reviewer_role_key': active.get('reviewer_role_key'),
                'comments': comments,
                'version_number': int(version_number) if version_number is not None else None,
            }
            if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
                self.session.execute(
                    text(
                        '''INSERT INTO pt.case_event
                           (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
                           VALUES (:e, :c, :a, N'ApprovalDecisionRecorded', :d, SYSUTCDATETIME())''',
                    ),
                    {
                        'e': str(uuid4()),
                        'c': str(case_id),
                        'a': str(self.principal.user_id),
                        'd': json.dumps(decision_details, default=str),
                    },
                )

            approved_quote_total_revenue = None
            approved_quote_version_number = None
            if workflow_status == 'Approved':
                fin = self.session.execute(
                    text(
                        '''SELECT vfr.total_revenue, pv.version_number
                           FROM pt.version_financial_result AS vfr
                           JOIN pt.pricing_version AS pv ON pv.version_id = vfr.version_id
                           WHERE vfr.version_id = :vid''',
                    ),
                    {'vid': str(version_id)},
                ).mappings().first()
                if fin and fin.get('total_revenue') is not None:
                    approved_quote_total_revenue = str(fin['total_revenue'])
                    approved_quote_version_number = int(fin['version_number'])
                    if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
                        self.session.execute(
                            text(
                                '''INSERT INTO pt.case_event
                                   (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
                                   VALUES (:e, :c, :a, N'ApprovedQuoteRecorded', :d, SYSUTCDATETIME())''',
                            ),
                            {
                                'e': str(uuid4()),
                                'c': str(case_id),
                                'a': str(self.principal.user_id),
                                'd': json.dumps(
                                    {
                                        'version_number': approved_quote_version_number,
                                        'total_revenue': approved_quote_total_revenue,
                                    },
                                    default=str,
                                ),
                            },
                        )

        return {
            'ready': True,
            'persistence': 'decision-recorded',
            'case_id': str(case_id),
            'request_id': str(request_id),
            'decision_id': str(decision_id),
            'workflow_status': workflow_status,
            'request_status': transition.request_status,
            'next_sequence': transition.next_sequence,
            'approved_quote_total_revenue': approved_quote_total_revenue,
            'approved_quote_version_number': approved_quote_version_number,
            'approved_quote_source': 'version_financial_result',
        }