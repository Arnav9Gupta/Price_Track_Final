"""User-facing workflow status labels for Step 6G sequential approvals."""
from __future__ import annotations


def normalize_role_key(role_key: str) -> str:
    key = (role_key or '').strip().lower().replace(' ', '_')
    if key in ('sales', 'saleslead'):
        return 'sales_lead'
    if key in ('bu', 'buhead'):
        return 'bu_head'
    return key


def workflow_status_for_active_step(role_key: str, *, initial_submission: bool) -> str:
    """Map the active pending reviewer role to the display workflow status."""
    rk = normalize_role_key(role_key)
    if rk == 'bu_head':
        return 'Submitted for BU Approval'
    if rk == 'sales_lead':
        return 'Awaiting Sales Lead Approval'
    if rk == 'evp':
        return 'Awaiting EVP Approval'
    return 'Submitted for approval' if initial_submission else 'Awaiting approval'


def workflow_status_for_request(request_status: str, active_role_key: str | None) -> str:
    status = (request_status or '').strip()
    if status == 'Approved':
        return 'Approved'
    if status in {'ChangesRequested', 'Rejected'}:
        return 'Rework Required'
    if status == 'Pending' and active_role_key:
        return workflow_status_for_active_step(active_role_key, initial_submission=False)
    return 'Submitted for approval'