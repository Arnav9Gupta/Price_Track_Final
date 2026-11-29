"""Base Scenario capture eligibility — rollout boundary for new Pricing Cases only."""
from datetime import datetime

# Cases created before this timestamp are excluded from automatic Base capture (UTC, naive).
# Set to first production deploy of this lifecycle on ARLML899; adjust during release checklist.
BASE_CAPTURE_ELIGIBLE_SINCE = datetime(2026, 11, 29, 0, 0, 0)


def case_eligible_for_base_capture(case_row) -> bool:
    """Historical cases (pre-rollout) never receive automatic Base capture."""
    if not case_row or case_row.get('created_at') is None:
        return False
    created = case_row['created_at']
    if isinstance(created, datetime) and created.tzinfo:
        created = created.replace(tzinfo=None)
    return created >= BASE_CAPTURE_ELIGIBLE_SINCE