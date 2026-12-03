"""Governance band boundary flags — preserve explicit SQL bit false (0) through formatting and routing."""
from __future__ import annotations


def inclusive_bit(value: object | None, default: bool) -> bool:
    if value is None:
        return default
    if value is False or value == 0:
        return False
    if value is True or value == 1:
        return True
    if isinstance(value, str):
        s = value.strip().casefold()
        if s in ('0', 'false', 'f', 'no'):
            return False
        if s in ('1', 'true', 't', 'yes'):
            return True
    return bool(value)


def normalize_governance_band(band: dict) -> dict:
    row = dict(band)
    if row.get('gm_min_inclusive') is None and row.get('gm_min') is not None and row.get('gm_max') is None:
        row['gm_min_inclusive'] = False
    elif row.get('gm_min_inclusive') is None:
        row['gm_min_inclusive'] = True
    if row.get('gm_max_inclusive') is None and row.get('gm_max') is not None and row.get('gm_min') is None:
        row['gm_max_inclusive'] = True
    elif row.get('gm_max_inclusive') is None:
        row['gm_max_inclusive'] = True
    return row


def normalize_governance_bands(bands: list[dict]) -> list[dict]:
    return [normalize_governance_band(b) for b in bands]