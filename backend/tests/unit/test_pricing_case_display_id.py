"""PricingCase API model accepts optional case_display_id."""
from uuid import uuid4
from datetime import datetime, timezone

from price_track.schemas.cases import PricingCase


def test_pricing_case_without_display_id():
    row = PricingCase(
        case_id=uuid4(),
        opportunity_id='006PT5A00000000001',
        proposal_number='PT5A-2026-0001',
        case_status='Draft',
        created_by=uuid4(),
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    assert row.case_display_id is None


def test_pricing_case_with_display_id():
    row = PricingCase(
        case_id=uuid4(),
        case_display_id='PT-0001',
        opportunity_id='006PT5A00000000001',
        proposal_number='PT5A-2026-0001',
        case_status='Draft',
        created_by=uuid4(),
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    assert row.case_display_id == 'PT-0001'