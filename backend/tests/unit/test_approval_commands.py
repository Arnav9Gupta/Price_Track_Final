"""Step 6G readiness and decision blockers without SQL Server."""
from uuid import uuid4

from price_track.services.approval_commands import (
    SubmissionContext,
    assess_decision_blockers,
    assess_submission_blockers,
)


def test_submission_blockers_pending_request():
    ctx = SubmissionContext(
        case_id='c1',
        draft_id='d1',
        current_revision='rev1',
        version_id='v1',
        version_status='Submitted',
        captured_revision='rev0',
        saved_revision='rev1',
        financial_result={'total_projected_gm_pct': '0.3'},
        effective_governance_count=1,
        provisional_promotion_blocked=False,
        latest_request_status='Pending',
        pending_request_for_version=True,
    )
    blockers = assess_submission_blockers(ctx)
    assert 'An approval request is already pending for this pricing case' in blockers
    assert 'An approval request is already pending for this pricing version' in blockers


def test_submission_blockers_fail_closed():
    ctx = SubmissionContext(
        case_id='c1', draft_id='d1', current_revision='rev1', version_id=None,
        version_status=None, captured_revision=None, saved_revision=None,
        financial_result=None, effective_governance_count=0,
    )
    blockers = assess_submission_blockers(ctx)
    assert 'Working Draft requires an explicit current Save Draft' in blockers
    assert any('governance' in b.casefold() for b in blockers)
    assert any('reviewer' in b.casefold() for b in blockers)


def test_decision_requires_assigned_reviewer():
    actor = uuid4()
    other = uuid4()
    steps = [{'sequence_number': 1, 'status': 'Pending', 'reviewer_user_id': other}]
    blockers = assess_decision_blockers(
        action='approve',
        request={'status': 'Pending', 'requested_by': str(uuid4())},
        steps=steps,
        actor_id=actor,
    )
    assert 'Actor is not the assigned reviewer for the active stage' in blockers
    assert any('unverified' in b.casefold() for b in blockers)


def test_decision_skips_contract_blockers_when_verified():
    actor = uuid4()
    steps = [{'sequence_number': 1, 'status': 'Pending', 'reviewer_user_id': actor}]
    blockers = assess_decision_blockers(
        action='approve',
        request={'status': 'Pending'},
        steps=steps,
        actor_id=actor,
        contract_verified=True,
    )
    assert not any('unverified' in b.casefold() for b in blockers)


def test_submission_blockers_allow_resubmit_after_changes_requested():
    ctx = SubmissionContext(
        case_id='c1',
        draft_id='d1',
        current_revision='rev2',
        version_id='v2',
        version_status='Returned',
        captured_revision='rev1',
        saved_revision='rev2',
        financial_result={'total_projected_gm_pct': '0.31'},
        effective_governance_count=1,
        provisional_promotion_blocked=False,
        latest_request_status='ChangesRequested',
        pending_request_for_version=False,
    )
    blockers = assess_submission_blockers(ctx)
    assert 'An approval request is already pending for this pricing case' not in blockers
    assert 'An approval request is already pending for this pricing version' not in blockers
    assert 'Pricing version is already submitted for this saved revision' not in blockers


def test_request_changes_requires_comments():
    actor = uuid4()
    steps = [{'sequence_number': 1, 'status': 'Pending', 'reviewer_user_id': actor}]
    blockers = assess_decision_blockers(
        action='request_changes',
        request={'status': 'Pending'},
        steps=steps,
        actor_id=actor,
        decision_payload_comments=None,
    )
    assert 'Return reason is required when requesting changes' in blockers