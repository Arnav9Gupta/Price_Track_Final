"""Pricing Master rate resolution for financial previews — never overwrites persisted effective rates."""
from __future__ import annotations

from copy import deepcopy

from sqlalchemy.orm import Session

from price_track.calculations.master_cost_lookup import master_cost_per_hour, master_price_per_hour


def enrich_resource_rows_with_pricing_master(
    session: Session,
    rows: list[dict],
    *,
    refresh_cost_from_master: bool = False,
) -> list[dict]:
    """
    Fill missing effective $/hr from pt.master_cost_rate for working-draft previews.

    When refresh_cost_from_master is True, authoritative cost replaces staged values
    (financial-calculate only). Snapshot rows must not call this helper.
    """
    out: list[dict] = []
    for raw in rows or []:
        row = deepcopy(raw)
        cost = row.get('effective_cost_rate')
        price = row.get('effective_price_rate')
        side = row.get('delivery_side')
        cat = row.get('category_snapshot')
        role = row.get('role_ref')
        exp = row.get('experience_snapshot')
        if refresh_cost_from_master or cost is None:
            resolved_cost = master_cost_per_hour(
                session,
                delivery_side=side,
                category_snapshot=cat,
                role_ref=role,
                experience_snapshot=exp,
            )
            if resolved_cost is not None:
                row['effective_cost_rate'] = resolved_cost
        if price is None:
            resolved = master_price_per_hour(
                session,
                delivery_side=side,
                category_snapshot=cat,
                role_ref=role,
                experience_snapshot=exp,
            )
            if resolved is not None:
                row['effective_price_rate'] = resolved
        if (
            row.get('rate_currency') is None
            and row.get('effective_cost_rate') is not None
            and row.get('effective_price_rate') is not None
        ):
            row['rate_currency'] = 'USD'
        out.append(row)
    return out