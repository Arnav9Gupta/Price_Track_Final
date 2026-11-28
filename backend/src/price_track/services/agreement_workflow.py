"""Step 6H client response and finalization rules without storage inference."""
from __future__ import annotations

from typing import Any, Literal

ResponseKind = Literal['Accepted', 'Rejected', 'ChangesRequested']

STORAGE_BLOCKER = 'Client response and agreement storage contract is unavailable'

WRITE_CONTRACT_BLOCKERS = (
    STORAGE_BLOCKER,
    'Client actor authority, response timestamp, agreement reference and duplicate policy require a verified contract',
    'Immutable agreed financial snapshot persistence is unverified',
)


def assess_agreement_status_blockers(version: dict[str, Any],
                                     approval_complete: bool | None) -> list[str]:
    blockers: list[str] = []
    if version.get('version_status') != 'Approved':
        blockers.append('Pricing version is not approved')
    if approval_complete is False:
        blockers.append('Required approval workflow is not complete for this version')
    elif approval_complete is None:
        blockers.append('Approval completion cannot be verified for this version')
    blockers.append(STORAGE_BLOCKER)
    return blockers


def validate_response_shape(response: ResponseKind, agreement_reference: str | None,
                            comments: str | None) -> list[str]:
    """Shape checks only; persistence remains blocked until contract verification."""
    errors: list[str] = []
    if response == 'Accepted' and not (agreement_reference or '').strip():
        errors.append('Agreement reference would be required for acceptance once storage is verified')
    if response == 'ChangesRequested' and not (comments or '').strip():
        errors.append('Client change request would require comments once storage is verified')
    if agreement_reference and len(agreement_reference) > 256:
        errors.append('Agreement reference exceeds supported length')
    if comments and len(comments) > 2000:
        errors.append('Comments exceed supported length')
    return errors


def assess_finalize_blockers(status_blockers: list[str]) -> list[str]:
    return status_blockers + [
        'An immutable accepted client response and agreed financial snapshot are required',
        'Duplicate finalization prevention requires verified agreement storage',
        *WRITE_CONTRACT_BLOCKERS,
    ]


def assess_record_blockers(status_blockers: list[str],
                           response_errors: list[str]) -> list[str]:
    return status_blockers + response_errors + list(WRITE_CONTRACT_BLOCKERS)