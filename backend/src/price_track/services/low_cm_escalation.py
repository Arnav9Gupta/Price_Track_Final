"""EVP in-app escalation after a successful pricing submission when Overall CM is at or below 10%."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from threading import Lock
from uuid import UUID

from fastapi import HTTPException

from price_track.calculations.low_contribution_margin import (
    LOW_OVERALL_CM_NOTIFICATION_TITLE,
    LOW_OVERALL_CM_THRESHOLD,
    LOW_OVERALL_CM_WARNING,
    overall_cm_below_warning_threshold,
)
from price_track.config import get_settings
from price_track.policies.local_dev_nine_personas import local_dev_persona_policy_active

_ESCALATION_LOCK = Lock()
_ESCALATION_SEEN: set[str] = set()

EVP_RECIPIENT_DISPLAY_NAME = 'EVP'
EVP_DEMO_EMAIL = 'evp@example.com'


@dataclass(frozen=True)
class LowCmEscalationPayload:
    title: str
    message: str
    recipient_role: str
    recipient_display_name: str
    recipient_email: str | None
    overall_cm_pct: str
    warning_threshold_pct: str
    total_revenue: str | None
    total_project_cost: str | None
    case_id: str
    opportunity_name: str | None
    proposal_number: str | None
    pricing_case_reference: str
    version_label: str | None
    revision: str | None
    submitted_by: str | None
    submitted_at: str
    navigation_anchor: str
    dedupe_key: str
    email_delivery: str


def escalation_dedupe_key(*, case_id: str, revision: str | None, submission_event_id: str) -> str:
    rev = revision or '—'
    return f'low-cm::{case_id}::{rev}::{submission_event_id}'


def _already_notified(key: str) -> bool:
    with _ESCALATION_LOCK:
        return key in _ESCALATION_SEEN


def _record_notified(key: str) -> None:
    with _ESCALATION_LOCK:
        _ESCALATION_SEEN.add(key)


def build_low_cm_notification(
    *,
    case_id: UUID,
    case_meta: dict,
    revision: str | None,
    version_number: int | None,
    submitter_name: str | None,
    submitter_email: str | None,
    submitted_at: str,
    overall_cm_pct: Decimal,
    total_revenue: Decimal | None,
    total_project_cost: Decimal | None,
    submission_event_id: str,
) -> LowCmEscalationPayload | None:
    if not overall_cm_below_warning_threshold(overall_cm_pct):
        return None
    dedupe_key = escalation_dedupe_key(
        case_id=str(case_id),
        revision=revision,
        submission_event_id=submission_event_id,
    )
    if _already_notified(dedupe_key):
        raise HTTPException(409, 'Low-margin escalation already recorded for this submission event')

    cm_display = (overall_cm_pct * 100).quantize(Decimal('0.01'))
    msg = (
        'Tech COE has submitted this pricing draft for approval despite the Overall Contribution '
        f'Margin warning. The submitted Overall CM is {cm_display}%, which is at or below the '
        f'{LOW_OVERALL_CM_THRESHOLD * 100:.0f}% threshold.'
    )
    settings = get_settings()
    restrict = local_dev_persona_policy_active(settings)
    email_delivery = (
        'in_app_only_development'
        if restrict
        else 'in_app_only_email_not_configured'
    )

    version_label = f'V{version_number}' if version_number is not None else None
    opportunity = case_meta.get('opportunity_name') or case_meta.get('opportunity_title')
    payload = LowCmEscalationPayload(
        title=LOW_OVERALL_CM_NOTIFICATION_TITLE,
        message=msg,
        recipient_role='evp',
        recipient_display_name=EVP_RECIPIENT_DISPLAY_NAME,
        recipient_email=EVP_DEMO_EMAIL if restrict else None,
        overall_cm_pct=str(overall_cm_pct),
        warning_threshold_pct=str(LOW_OVERALL_CM_THRESHOLD),
        total_revenue=str(total_revenue) if total_revenue is not None else None,
        total_project_cost=str(total_project_cost) if total_project_cost is not None else None,
        case_id=str(case_id),
        opportunity_name=str(opportunity) if opportunity is not None else None,
        proposal_number=str(case_meta.get('proposal_number')) if case_meta.get('proposal_number') else None,
        pricing_case_reference=str(case_meta.get('case_reference') or case_id),
        version_label=version_label,
        revision=revision,
        submitted_by=submitter_name or submitter_email,
        submitted_at=submitted_at,
        navigation_anchor='sec-fin',
        dedupe_key=dedupe_key,
        email_delivery=email_delivery,
    )
    _record_notified(dedupe_key)
    return payload


def format_notification_warning_context() -> str:
    return LOW_OVERALL_CM_WARNING


def reset_escalation_dedupe_for_tests() -> None:
    with _ESCALATION_LOCK:
        _ESCALATION_SEEN.clear()