"""Approval submission contract and low-CM notification gates (no SQL Server)."""
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.calculations.low_contribution_margin import overall_cm_below_warning_threshold
from price_track.services.approval_commands import SubmissionContext, assess_business_submission_blockers


def test_business_submission_blockers_no_write_contract_placeholder_when_contract_ready():
    ctx = SubmissionContext(
        case_id='c1',
        draft_id='d1',
        current_revision='rev-1',
        version_id=str(uuid4()),
        version_status='Provisional',
        captured_revision='rev-1',
        saved_revision='rev-1',
        financial_result={'total_revenue': 1},
        effective_governance_count=1,
        provisional_promotion_blocked=False,
    )
    blockers = assess_business_submission_blockers(ctx)
    assert not any('unverified' in b.casefold() for b in blockers)
    assert blockers == []


def test_submission_service_blocks_when_contract_unverified(monkeypatch):
    from price_track.services import approval_submission as mod

    class FakeWrites:
        def contract_available(self):
            return False

    class Svc(mod.ApprovalSubmissionService):
        def __init__(self):
            self.writes = FakeWrites()

    svc = Svc()
    with pytest.raises(HTTPException) as err:
        svc.submit(uuid4())
    assert err.value.status_code == 409
    detail = err.value.detail
    assert detail['persistence'] == 'blocked-unverified-contract'
    assert 'Persisted approval submission transaction is unverified' in detail['blockers']


@pytest.mark.parametrize(
    'cm,expects',
    [
        (Decimal('0.08'), True),
        (Decimal('0.10'), True),
        (Decimal('0.1001'), False),
    ],
)
def test_low_cm_notification_threshold_matches_submitted_snapshot(cm, expects):
    assert overall_cm_below_warning_threshold(cm) is expects