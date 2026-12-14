"""USD working-draft rate_currency backfill for manual $/hr entry (never overrides explicit currency)."""
from __future__ import annotations


def backfill_usd_rate_currency_for_working_draft(
    changes: dict,
    *,
    draft_currency_code: str | None,
    stored: dict | None = None,
) -> None:
    """
    When persisted effective rates exist but rate_currency is unset on a USD reporting draft,
    set rate_currency to USD. Skips when the client sent a non-null currency or stored row already
  has a non-USD code.
    """
    if changes.get('rate_currency') is not None:
        return
    draft_ccy = (draft_currency_code or '').strip().upper()
    if draft_ccy and draft_ccy != 'USD':
        return

    cost = changes.get('effective_cost_rate') if 'effective_cost_rate' in changes else None
    price = changes.get('effective_price_rate') if 'effective_price_rate' in changes else None
    if stored is not None:
        if 'effective_cost_rate' not in changes:
            cost = stored.get('effective_cost_rate')
        if 'effective_price_rate' not in changes:
            price = stored.get('effective_price_rate')
        if stored.get('rate_currency') is not None:
            return

    if cost is None and price is None:
        return
    changes['rate_currency'] = 'USD'


def effective_rates_present(record: dict) -> bool:
    return record.get('effective_cost_rate') is not None or record.get('effective_price_rate') is not None