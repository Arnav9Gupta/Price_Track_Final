"""Local-development-only identities for shared pricing case access (PriceTrack_Dev)."""

from __future__ import annotations

from typing import Final

from price_track.config import Settings

# Verified development roster — do not use in staging or production policy.
NINE_DEV_PERSONA_EMAILS: Final[frozenset[str]] = frozenset(
    email.lower()
    for email in (
        'aarav.rao@example.com',
        'priya.menon@example.com',
        'neha.kapoor@example.com',
        'evp@example.com',
        'ceo@example.com',
        'sales.lead@example.com',
        'hr.spoc1@example.com',
        'hr.spoc2@example.com',
        'asha.verma@example.com',
    )
)


def is_nine_persona_email(email: str | None) -> bool:
    if not email:
        return False
    return email.strip().lower() in NINE_DEV_PERSONA_EMAILS


def local_dev_persona_policy_active(settings: Settings) -> bool:
    """True when dev-only case-access policy may run (never on remote/staging DB names)."""
    if settings.app_env != 'development':
        return False
    if settings.price_track_database != 'PriceTrack_Dev':
        return False
    if settings.allow_remote_sql_server:
        return False
    return True


def dev_persona_shared_case_read_enabled(settings: Settings, email: str | None) -> bool:
    if not settings.local_dev_nine_personas_case_access:
        return False
    if not local_dev_persona_policy_active(settings):
        return False
    return is_nine_persona_email(email)


def dev_persona_effective_rate_write_enabled(settings: Settings, email: str | None) -> bool:
    """Local-dev only: nine demo identities may PATCH effective hourly rates on editable drafts."""
    return dev_persona_shared_case_read_enabled(settings, email)


def hr_demo_financial_exception_active(settings: Settings) -> bool:
    """HR may honor financial_view only on PriceTrack_Dev local development (not production)."""
    if settings.price_track_database != 'PriceTrack_Dev':
        return False
    if settings.allow_remote_sql_server:
        return False
    if settings.app_env not in ('development', 'test'):
        return False
    return True


def hr_demo_financial_view_allowed(settings: Settings, email: str | None) -> bool:
    if not email or not email.strip().lower().startswith('hr.'):
        return True
    if not hr_demo_financial_exception_active(settings):
        return False
    return is_nine_persona_email(email)