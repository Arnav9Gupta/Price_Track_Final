"""Normalize Salesforce opportunity identifiers for cross-database joins."""


def normalize_opportunity_id(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = str(value).strip()
    if not trimmed:
        return None
    return trimmed.upper()