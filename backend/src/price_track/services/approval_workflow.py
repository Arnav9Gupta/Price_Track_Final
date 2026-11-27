"""Internal Step 6G transition contract; no authority is inferred from a caller."""
from dataclasses import dataclass
from fastapi import HTTPException


@dataclass(frozen=True)
class Transition:
    decision: str
    step_status: str
    request_status: str
    next_sequence: int | None


def sequential_transition(steps, active_sequence, decision):
    """Derive one decision without changing an immutable pricing input."""
    ordered = sorted(steps, key=lambda row: row['sequence_number'])
    numbers = [row['sequence_number'] for row in ordered]
    if (not numbers or any(type(n) is not int or n < 1 for n in numbers)
            or len(set(numbers)) != len(numbers)):
        raise HTTPException(409, 'Approval stages are missing or ambiguous')
    active = next((row for row in ordered if row['sequence_number'] == active_sequence), None)
    if active is None or active['status'] != 'Pending':
        raise HTTPException(409, 'Approval stage is not pending')
    if any(row['status'] != 'Approved' for row in ordered if row['sequence_number'] < active_sequence):
        raise HTTPException(409, 'Earlier approval stages are incomplete')
    if any(row['status'] not in ('Locked', 'Waiting') for row in ordered
           if row['sequence_number'] > active_sequence):
        raise HTTPException(409, 'Later approval stage was advanced unexpectedly')
    if decision == 'Approve':
        later = [n for n in numbers if n > active_sequence]
        return Transition(decision, 'Approved', 'Pending' if later else 'Approved',
                          min(later) if later else None)
    if decision == 'Reject':
        return Transition(decision, 'Rejected', 'Rejected', None)
    if decision == 'Request Changes':
        return Transition(decision, 'ChangesRequested', 'ChangesRequested', None)
    raise HTTPException(422, 'Unsupported approval decision')


def require_write_prerequisites(*, saved_revision, captured_revision,
                                financial_result, achieved_gm, governance_approved,
                                reviewers_resolved, permission_verified,
                                version_promotion_authorized):
    """Fail before DML while deployed business contracts remain unresolved."""
    missing = []
    if not saved_revision or saved_revision != captured_revision:
        missing.append('Matching saved and captured content revisions required')
    if financial_result is None or achieved_gm is None:
        missing.append('Complete final financial result and achieved GM required')
    if not governance_approved:
        missing.append('Approved effective governance configuration required')
    if not reviewers_resolved or not permission_verified:
        missing.append('Resolved reviewers with explicit decision permissions required')
    if not version_promotion_authorized:
        missing.append('P2 provisional-version promotion is prohibited')
    if missing:
        raise HTTPException(409, {'blockers': missing})
