"""Notification inbox copy is derived from verified pt.notification_event columns."""
from price_track.services.notification_messages import (
    format_notification_message,
    low_cm_dedupe_key,
    transition_slug_for_workflow_status,
    workflow_dedupe_key,
)


def test_workflow_dedupe_is_per_transition_and_recipient():
    key1 = workflow_dedupe_key(
        approval_request_id='00000000-0000-4000-8000-000000000001',
        transition='submitted_bu',
        recipient_user_id='00000000-0000-4000-8000-000000000002',
    )
    key2 = workflow_dedupe_key(
        approval_request_id='00000000-0000-4000-8000-000000000001',
        transition='awaiting_sales_lead',
        recipient_user_id='00000000-0000-4000-8000-000000000002',
    )
    assert key1 != key2
    assert 'submitted_bu' in key1
    assert 'awaiting_sales_lead' in key2


def test_workflow_message_is_immutable_per_dedupe_key():
    key = workflow_dedupe_key(
        approval_request_id='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
        transition=transition_slug_for_workflow_status('Submitted for BU Approval'),
        recipient_user_id='11111111-2222-3333-4444-555555555555',
    )
    first = format_notification_message(
        event_type='ApprovalWorkflowProgress',
        dedupe_key=key,
        case_display_id='PC-001',
        case_id=None,
    )
    later = format_notification_message(
        event_type='ApprovalWorkflowProgress',
        dedupe_key=key,
        case_display_id='PC-001',
        case_id=None,
    )
    assert first['body'] == later['body'] == 'PC-001: Submitted for BU Approval'


def test_low_cm_dedupe_is_separate_from_workflow():
    lcm = low_cm_dedupe_key(
        approval_request_id='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
        recipient_user_id='11111111-2222-3333-4444-555555555555',
    )
    assert lcm.startswith('lcm|')
    msg = format_notification_message(
        event_type='LowContributionMarginSubmission',
        dedupe_key=lcm,
        case_display_id='PC-002',
        case_id=None,
    )
    assert 'escalation' in msg['body'].casefold()