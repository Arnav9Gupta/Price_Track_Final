"""Step 6G application rules without authority inference or live DML."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from price_track.services.approval_workflow import sequential_transition

WRITE_CONTRACT_BLOCKERS = (
    'Persisted approval submission transaction is unverified',
    'Resolved reviewer assignments require verified Project Tracker directory access',
    'Explicit decision permissions require verified access_role_permission mapping',
)

DECISION_ACTIONS = {
    'approve': 'Approve',
    'reject': 'Reject',
    'request_changes': 'Request Changes',
}


@dataclass(frozen=True)
class SubmissionContext:
    case_id: str
    draft_id: str
    current_revision: str | None
    version_id: str | None
    version_status: str | None
    captured_revision: str | None
    saved_revision: str | None
    financial_result: dict[str, Any] | None
    effective_governance_count: int
    provisional_promotion_blocked: bool = True
    latest_request_status: str | None = None
    pending_request_for_version: bool = False


def assess_business_submission_blockers(ctx: SubmissionContext) -> list[str]:
    """Blockers that must clear before submission; excludes retired contract placeholders."""
    blockers: list[str] = []
    if not ctx.saved_revision or ctx.saved_revision != ctx.current_revision:
        blockers.append('Working Draft requires an explicit current Save Draft')
    if ctx.effective_governance_count != 1:
        blockers.append('Exactly one approved effective governance version is required')
    if ctx.provisional_promotion_blocked:
        blockers.append('P2 provisional-version promotion is prohibited until workflow is verified')
    return blockers


def assess_submission_blockers(ctx: SubmissionContext) -> list[str]:
    blockers = assess_business_submission_blockers(ctx)
    if ctx.provisional_promotion_blocked:
        blockers.append(WRITE_CONTRACT_BLOCKERS[0])
        blockers.extend(WRITE_CONTRACT_BLOCKERS[1:])
    else:
        if ctx.latest_request_status == 'Pending':
            blockers.append('An approval request is already pending for this pricing case')
        if ctx.pending_request_for_version:
            blockers.append('An approval request is already pending for this pricing version')
        elif ctx.version_status == 'Submitted':
            pending = ctx.version_id and ctx.captured_revision == ctx.current_revision
            if pending:
                blockers.append('Pricing version is already submitted for this saved revision')
    return blockers


def assess_decision_blockers(
    *,
    action: str,
    request: dict[str, Any],
    steps: list[dict[str, Any]],
    actor_id: UUID,
    decision_payload_comments: str | None = None,
    contract_verified: bool = False,
) -> list[str]:
    blockers: list[str] = []
    if action not in DECISION_ACTIONS:
        blockers.append('Unsupported approval decision')
        return blockers + list(WRITE_CONTRACT_BLOCKERS)
    if request.get('status') != 'Pending':
        blockers.append('Approval request is not pending')
    active = next((s for s in steps if s.get('status') == 'Pending'), None)
    if active is None:
        blockers.append('No pending approval stage for this request')
    elif str(active.get('reviewer_user_id', '')).lower() != str(actor_id).lower():
        blockers.append('Actor is not the assigned reviewer for the active stage')
    else:
        try:
            sequential_transition(steps, int(active['sequence_number']), DECISION_ACTIONS[action])
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
            blockers.append(detail)
    if action == 'request_changes' and not (decision_payload_comments or '').strip():
        blockers.append('Return reason is required when requesting changes')
    if any(s.get('status') == 'Approved' and s.get('decision_id') for s in steps):
        blockers.append('Historical approval stages must not be overwritten')
    if not contract_verified:
        blockers.extend(WRITE_CONTRACT_BLOCKERS)
    return blockers


def blocked_write_payload(operation: str, *, case_id: UUID, version_id: str | None,
                          blockers: list[str], request_id: UUID | None = None) -> dict:
    body = {
        'operation': operation,
        'ready': False,
        'persistence': 'blocked-unverified-contract',
        'case_id': str(case_id),
        'version_id': version_id,
        'blockers': blockers,
    }
    if request_id is not None:
        body['request_id'] = str(request_id)
    return body