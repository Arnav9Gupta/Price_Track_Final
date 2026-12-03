"""Reconstruct durable inbox copy from pt.notification_event (no title/json columns)."""
from __future__ import annotations

import re
from typing import Any

# PriceTrack_Dev UQ_notification_dedupe — keep keys comfortably under typical NVARCHAR limits.
MAX_DEDUPE_KEY_LEN = 256

WORKFLOW_TRANSITION_LABELS: dict[str, str] = {
    'submitted_bu': 'Submitted for BU Approval',
    'awaiting_sales_lead': 'Awaiting Sales Lead Approval',
    'awaiting_evp': 'Awaiting EVP Approval',
    'approved': 'Approved',
    'rework_required': 'Rework Required',
}

_AWP = re.compile(
    r'^awp\|r:(?P<request>[0-9a-f-]{36})\|t:(?P<transition>[a-z0-9_]+)\|u:(?P<user>[0-9a-f-]{36})$',
    re.I,
)
_LCM = re.compile(r'^lcm\|r:(?P<request>[0-9a-f-]{36})\|u:(?P<user>[0-9a-f-]{36})$', re.I)


def _label(case_ref: str, status: str) -> str:
    ref = case_ref or 'Pricing case'
    return f'{ref}: {status}'


def format_notification_message(
    *,
    event_type: str | None,
    dedupe_key: str | None,
    case_display_id: str | None,
    case_id: str | None,
) -> dict[str, Any]:
    case_ref = (case_display_id or '').strip() or (case_id or '').strip() or 'Pricing case'
    etype = (event_type or '').strip()
    key = (dedupe_key or '').strip()

    if etype == 'ApprovalWorkflowProgress':
        match = _AWP.match(key)
        if match:
            transition = match.group('transition')
            label = WORKFLOW_TRANSITION_LABELS.get(transition, transition.replace('_', ' ').title())
            return {
                'title': label,
                'body': _label(case_ref, label),
                'navigation_anchor': 'sec-rev',
                'workflow_status': label,
            }

    if etype == 'LowContributionMarginSubmission':
        return {
            'title': 'Low Overall CM escalation',
            'body': _label(case_ref, 'Low Overall CM escalation (EVP notice — not an extra approver)'),
            'navigation_anchor': 'sec-fin',
            'workflow_status': None,
        }

    if etype == 'PricingSubmitted':
        return {
            'title': 'Pricing submitted',
            'body': _label(case_ref, 'Pricing submitted (historical record)'),
            'navigation_anchor': 'sec-rev',
            'workflow_status': None,
        }

    if etype.startswith('Renewal'):
        return {
            'title': 'Renewal notice',
            'body': _label(case_ref, etype.replace('Renewal', 'Renewal ').strip()),
            'navigation_anchor': 'sec-eff',
            'workflow_status': None,
        }

    if key.startswith('renewal-cola-auto::'):
        return {
            'title': 'Regional COLA applied',
            'body': _label(case_ref, 'Regional COLA applied — review renewal terms'),
            'navigation_anchor': 'sec-eff',
            'workflow_status': None,
        }

    return {
        'title': etype or 'Notification',
        'body': _label(case_ref, etype or 'In-app notification'),
        'navigation_anchor': 'sec-rev',
        'workflow_status': None,
    }


def workflow_dedupe_key(
    *,
    approval_request_id: str,
    transition: str,
    recipient_user_id: str,
) -> str:
    slug = transition.strip().lower()
    key = f'awp|r:{approval_request_id}|t:{slug}|u:{recipient_user_id}'
    if len(key) > MAX_DEDUPE_KEY_LEN:
        raise ValueError('Workflow notification dedupe_key exceeds column limit')
    return key


def low_cm_dedupe_key(*, approval_request_id: str, recipient_user_id: str) -> str:
    key = f'lcm|r:{approval_request_id}|u:{recipient_user_id}'
    if len(key) > MAX_DEDUPE_KEY_LEN:
        raise ValueError('Low-CM notification dedupe_key exceeds column limit')
    return key


def transition_slug_for_workflow_status(workflow_status: str) -> str:
    mapping = {
        'Submitted for BU Approval': 'submitted_bu',
        'Awaiting Sales Lead Approval': 'awaiting_sales_lead',
        'Awaiting EVP Approval': 'awaiting_evp',
        'Approved': 'approved',
        'Rework Required': 'rework_required',
    }
    return mapping.get(workflow_status, workflow_status.lower().replace(' ', '_'))