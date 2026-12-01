"""Allowed Working Draft resource dropdown values (Live Mode nine-persona editing)."""
from __future__ import annotations

from typing import Final

LIVE_RESOURCE_CATEGORIES: Final[frozenset[str]] = frozenset(
    {'Analytics', 'Data Engineering', 'BI', 'AIML'}
)
LIVE_RESOURCE_ROLES: Final[frozenset[str]] = frozenset(
    {'Analyst', 'Senior Analyst', 'Lead Analyst'}
)
LIVE_RESOURCE_EXPERIENCE: Final[frozenset[str]] = frozenset(
    {'0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs'}
)


def normalize_experience_snapshot(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    return text.replace('\u2013', '-')


def validate_resource_dropdown_fields(
    *,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
) -> None:
    """Raise ValueError when a non-null field is outside the Live estimation roster."""
    if category_snapshot is not None:
        cat = category_snapshot.strip()
        if cat and cat not in LIVE_RESOURCE_CATEGORIES:
            raise ValueError('category_snapshot is outside allowed Live categories')
    if role_ref is not None:
        role = role_ref.strip()
        if role and role not in LIVE_RESOURCE_ROLES:
            raise ValueError('role_ref is outside allowed Live roles')
    if experience_snapshot is not None:
        exp = normalize_experience_snapshot(experience_snapshot)
        if exp and exp not in LIVE_RESOURCE_EXPERIENCE:
            raise ValueError('experience_snapshot is outside allowed Live experience bands')