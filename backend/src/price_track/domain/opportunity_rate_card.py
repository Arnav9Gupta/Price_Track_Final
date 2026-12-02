"""Map Salesforce opportunity type to the three Live rate-card labels."""

from __future__ import annotations

RATE_CARD_RENEWAL = 'Renewal'
RATE_CARD_EXISTING = 'New Business · Existing customer'
RATE_CARD_NEW = 'New Business · New customer'

_CANONICAL = frozenset({RATE_CARD_RENEWAL, RATE_CARD_EXISTING, RATE_CARD_NEW})

_SALESFORCE_TO_RATE_CARD: dict[str, str] = {
    'expansion': RATE_CARD_EXISTING,
    'existing expansion': RATE_CARD_EXISTING,
    'new business': RATE_CARD_NEW,
    'existing new business': RATE_CARD_NEW,
    'renewal': RATE_CARD_RENEWAL,
    'existing renewal': RATE_CARD_RENEWAL,
}


def _normalize_key(value: str) -> str:
    return value.strip().lower().replace('  ', ' ')


def map_salesforce_opportunity_type_to_rate_card(raw: str | None) -> tuple[str | None, str | None, bool]:
    """
    Returns (rate_card_type, source_opportunity_type, unmapped).
    Mirrors frontend liveRateCardType.ts.
    """
    source = (raw or '').strip()
    if not source:
        return None, None, True
    if source in _CANONICAL:
        return source, source, False
    mapped = _SALESFORCE_TO_RATE_CARD.get(_normalize_key(source))
    if mapped:
        return mapped, source, False
    return None, source, True


def is_renewal_rate_card(rate_card_type: str | None) -> bool:
    return rate_card_type == RATE_CARD_RENEWAL