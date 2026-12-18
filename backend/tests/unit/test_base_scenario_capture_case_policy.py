"""Rollout vs lifecycle: date eligibility is not Save Draft authorization."""
from datetime import datetime

from price_track.policies.base_scenario_policy import case_eligible_for_base_capture, parse_rollout_utc


def test_rollout_makes_nov_24_2026_cases_date_eligible():
    boundary = parse_rollout_utc('2026-11-24T00:00:00Z')
    created = datetime(2026, 11, 24, 0, 0, 0)
    assert case_eligible_for_base_capture({'created_at': created}, rollout_utc=boundary) is True


def test_rollout_does_not_inspect_case_status():
    """Capture gating uses pricing_case.created_at only — not case_status or draft_status."""
    boundary = parse_rollout_utc('2026-11-24T00:00:00Z')
    approved_row = {'created_at': datetime(2026, 11, 24, 0, 0, 0), 'case_status': 'Approved'}
    assert case_eligible_for_base_capture(approved_row, rollout_utc=boundary) is True
    submitted_row = {'created_at': datetime(2026, 11, 24, 0, 0, 0), 'case_status': 'Submitted'}
    assert case_eligible_for_base_capture(submitted_row, rollout_utc=boundary) is True


def test_capture_disabled_when_rollout_unset_matches_dev_config():
    assert case_eligible_for_base_capture({'created_at': datetime(2026, 11, 24)}, rollout_utc=None) is False