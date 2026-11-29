"""Base Scenario capture eligibility — configurable UTC rollout boundary."""
from datetime import datetime, timezone
from typing import Any

# Verified: CaseService.create persists pricing_case.created_at as UTC with tzinfo stripped.
PRICE_TRACK_CASE_CREATED_AT_NAIVE_IS_UTC = True

_ROLLOUT_SETTING_KEY = 'base_capture_eligible_since_utc'


def parse_rollout_utc(value: str) -> datetime:
    """Parse immutable rollout instant as timezone-aware UTC, return naive UTC for comparisons."""
    text = value.strip()
    if not text:
        raise ValueError('Empty rollout timestamp')
    if text.endswith('Z'):
        text = text[:-1] + '+00:00'
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError('Rollout timestamp must include UTC offset or Z suffix')
    utc = parsed.astimezone(timezone.utc)
    return utc.replace(tzinfo=None)


def get_rollout_boundary() -> datetime | None:
    """Load rollout from application settings. Missing or invalid config disables automatic capture."""
    try:
        from price_track.config import get_settings

        raw = get_settings().base_capture_eligible_since_utc
    except Exception:
        return None
    if raw is None or not str(raw).strip():
        return None
    try:
        return parse_rollout_utc(str(raw))
    except ValueError:
        return None


def normalize_case_created_at(created: Any) -> datetime | None:
    """Normalize pricing_case.created_at to naive UTC for comparison."""
    if created is None or not isinstance(created, datetime):
        return None
    if created.tzinfo is not None:
        return created.astimezone(timezone.utc).replace(tzinfo=None)
    if not PRICE_TRACK_CASE_CREATED_AT_NAIVE_IS_UTC:
        return None
    return created


def automatic_base_capture_enabled(rollout_utc: datetime | None | object = ...) -> bool:
    boundary = get_rollout_boundary() if rollout_utc is ... else rollout_utc
    return boundary is not None


def case_eligible_for_base_capture(
    case_row,
    *,
    rollout_utc: datetime | None | object = ...,
) -> bool:
    """Historical cases (pre-rollout) and unset rollout never receive automatic Base capture."""
    boundary = get_rollout_boundary() if rollout_utc is ... else rollout_utc
    if boundary is None:
        return False
    if not case_row or case_row.get('created_at') is None:
        return False
    created = normalize_case_created_at(case_row['created_at'])
    if created is None:
        return False
    return created >= boundary