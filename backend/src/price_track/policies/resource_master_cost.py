"""Database-controlled resource cost ($/hr) — authoritative pt.master_cost_rate lookup."""
from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.calculations.master_cost_lookup import master_cost_per_hour, master_price_per_hour

_PRICING_MASTER_REF = 'Pricing Master'


class MasterCostLookupStatus:
    def __init__(
        self,
        *,
        cost_per_hour: Decimal | None = None,
        price_per_hour: Decimal | None = None,
        match_count: int = 0,
        table_exists: bool = True,
    ):
        self.cost_per_hour = cost_per_hour
        self.price_per_hour = price_per_hour
        self.match_count = match_count
        self.table_exists = table_exists


def _normalize_side(delivery_side: str | None) -> str | None:
    text_side = (delivery_side or '').strip()
    low = text_side.lower()
    if low == 'onshore':
        return 'Onshore'
    if low == 'offshore':
        return 'Offshore'
    return text_side or None


def classification_lookup_ready(
    *,
    delivery_side: str | None,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
) -> bool:
    side = _normalize_side(delivery_side)
    cat = (category_snapshot or '').strip()
    role = (role_ref or '').strip()
    exp = (experience_snapshot or '').strip().replace('\u2013', '-')
    return bool(side in {'Onshore', 'Offshore'} and cat and role and exp)


def lookup_master_cost_status(
    session: Session,
    *,
    delivery_side: str,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
) -> MasterCostLookupStatus:
    exists = session.scalar(text("SELECT OBJECT_ID(N'pt.master_cost_rate', N'U')"))
    if not exists:
        return MasterCostLookupStatus(table_exists=False)

    side = _normalize_side(delivery_side)
    cat = (category_snapshot or '').strip()
    role = (role_ref or '').strip()
    exp = (experience_snapshot or '').strip().replace('\u2013', '-')
    if side not in {'Onshore', 'Offshore'} or not cat or not role or not exp:
        return MasterCostLookupStatus(match_count=0)

    count = session.scalar(
        text(
            '''
        SELECT COUNT(*)
        FROM pt.master_cost_rate
        WHERE delivery_side = :side
          AND LTRIM(RTRIM(category_snapshot)) = :cat
          AND LTRIM(RTRIM(role_ref)) = :role
          AND REPLACE(LTRIM(RTRIM(experience_snapshot)), NCHAR(8211), N'-') = :exp
        '''
        ),
        {'side': side, 'cat': cat, 'role': role, 'exp': exp},
    )
    match_count = int(count or 0)
    if match_count == 0:
        return MasterCostLookupStatus(match_count=0)

    cost = master_cost_per_hour(
        session,
        delivery_side=side,
        category_snapshot=cat,
        role_ref=role,
        experience_snapshot=exp,
    )
    price = master_price_per_hour(
        session,
        delivery_side=side,
        category_snapshot=cat,
        role_ref=role,
        experience_snapshot=exp,
    )
    return MasterCostLookupStatus(
        cost_per_hour=cost,
        price_per_hour=price,
        match_count=match_count,
    )


def _decimal_equal(left, right) -> bool:
    if left is None and right is None:
        return True
    if left is None or right is None:
        return False
    return Decimal(str(left)).normalize() == Decimal(str(right)).normalize()


def enforce_database_controlled_cost(session, stored: dict, changes: dict) -> dict:
    """
    When classification is complete, force effective_cost_rate from pt.master_cost_rate.
    Reject client attempts to override cost. Preserve existing price provenance rules.
    """
    merged = dict(changes)
    merged.pop('rate_source_ref', None)

    side = merged.get('delivery_side', stored.get('delivery_side'))
    cat = merged.get('category_snapshot', stored.get('category_snapshot'))
    role = merged.get('role_ref', stored.get('role_ref'))
    exp = merged.get('experience_snapshot', stored.get('experience_snapshot'))

    rate_keys = {'effective_cost_rate', 'effective_price_rate'}
    class_keys = {'delivery_side', 'category_snapshot', 'role_ref', 'experience_snapshot'}
    rates_touched = bool(set(changes) & rate_keys)
    class_touched = bool(set(changes) & class_keys)

    if not classification_lookup_ready(
        delivery_side=side,
        category_snapshot=cat,
        role_ref=role,
        experience_snapshot=exp,
    ):
        if 'effective_cost_rate' in changes and changes.get('effective_cost_rate') is not None:
            raise HTTPException(
                422,
                'Cost ($/hr) is database-controlled; complete category, role, and experience before persisting cost',
            )
        return merged

    if not changes:
        return merged

    status = lookup_master_cost_status(
        session,
        delivery_side=side,
        category_snapshot=cat,
        role_ref=role,
        experience_snapshot=exp,
    )
    if not status.table_exists:
        raise HTTPException(503, 'Pricing Master cost table is not available')
    if status.match_count > 1:
        raise HTTPException(
            422,
            'Multiple Pricing Master cost rates match this category · role · experience combination',
        )
    if status.match_count == 0 or status.cost_per_hour is None:
        raise HTTPException(
            422,
            'No Pricing Master cost rate for this category · role · experience combination',
        )

    client_cost = changes.get('effective_cost_rate')
    if client_cost is not None and not _decimal_equal(client_cost, status.cost_per_hour):
        raise HTTPException(422, 'Cost ($/hr) is database-controlled and cannot be overridden')

    stored_cost = stored.get('effective_cost_rate')
    if (
        client_cost is None
        and stored_cost is not None
        and class_touched
        and not _decimal_equal(stored_cost, status.cost_per_hour)
    ):
        merged['effective_cost_rate'] = status.cost_per_hour
    elif client_cost is not None or class_touched or stored_cost is None:
        merged['effective_cost_rate'] = status.cost_per_hour

    price_in = merged.get('effective_price_rate', stored.get('effective_price_rate'))
    master_price = status.price_per_hour
    if master_price is None:
        master_price = master_price_per_hour(
            session,
            delivery_side=side,
            category_snapshot=cat,
            role_ref=role,
            experience_snapshot=exp,
        )

    if (
        price_in is not None
        and master_price is not None
        and _decimal_equal(price_in, master_price)
        and _decimal_equal(merged.get('effective_cost_rate'), status.cost_per_hour)
    ):
        merged['rate_source_ref'] = _PRICING_MASTER_REF
        if rates_touched or class_touched:
            if not (merged.get('location_type') or stored.get('location_type')):
                merged['location_type'] = _normalize_side(side)
    else:
        merged['rate_source_ref'] = None

    return merged


def validate_scenario_apply_master_costs(session: Session, lines: list[dict]) -> None:
    """Ensure scenario resources match authoritative master cost before apply."""
    for line in lines or []:
        side = line.get('delivery_side')
        cat = line.get('category_snapshot')
        role = line.get('role_ref')
        exp = line.get('experience_snapshot')
        if not classification_lookup_ready(
            delivery_side=side,
            category_snapshot=cat,
            role_ref=role,
            experience_snapshot=exp,
        ):
            raise HTTPException(422, 'Scenario resource classification is incomplete')
        status = lookup_master_cost_status(
            session,
            delivery_side=side,
            category_snapshot=cat,
            role_ref=role,
            experience_snapshot=exp,
        )
        if status.match_count > 1:
            raise HTTPException(
                422,
                'Multiple Pricing Master cost rates match a scenario resource combination',
            )
        if status.match_count == 0 or status.cost_per_hour is None:
            raise HTTPException(
                422,
                'No Pricing Master cost rate for a scenario resource combination',
            )
        snapshot_cost = line.get('effective_cost_rate')
        if snapshot_cost is not None and not _decimal_equal(snapshot_cost, status.cost_per_hour):
            raise HTTPException(
                409,
                'Scenario resource cost no longer matches Pricing Master; re-save the scenario before apply',
            )
        line['effective_cost_rate'] = status.cost_per_hour