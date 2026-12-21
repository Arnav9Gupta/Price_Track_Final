"""Optional Pricing Master cost lookup — never overwrites saved draft effective rates."""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def master_cost_per_hour(
    session: Session,
    *,
    delivery_side: str,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
) -> Decimal | None:
    """Return pt.master_cost_rate.cost_per_hour when table exists and a row matches."""
    exists = session.scalar(
        text("SELECT OBJECT_ID(N'pt.master_cost_rate', N'U')"),
    )
    if not exists:
        return None
    cat = (category_snapshot or '').strip()
    role = (role_ref or '').strip()
    exp = (experience_snapshot or '').strip().replace('\u2013', '-')
    if not cat or not role or not exp:
        return None
    side = (delivery_side or '').strip()
    if side.lower() == 'onshore':
        side = 'Onshore'
    elif side.lower() == 'offshore':
        side = 'Offshore'
    else:
        return None
    value = session.scalar(
        text(
            '''
        SELECT TOP (1) cost_per_hour
        FROM pt.master_cost_rate
        WHERE delivery_side = :side
          AND LTRIM(RTRIM(category_snapshot)) = :cat
          AND LTRIM(RTRIM(role_ref)) = :role
          AND REPLACE(LTRIM(RTRIM(experience_snapshot)), NCHAR(8211), N'-') = :exp
        '''
        ),
        {'side': side, 'cat': cat, 'role': role, 'exp': exp},
    )
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def master_price_per_hour(
    session: Session,
    *,
    delivery_side: str,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
) -> Decimal | None:
    """Return pt.master_cost_rate.price_per_hour when the column exists and a row matches."""
    exists = session.scalar(
        text("SELECT OBJECT_ID(N'pt.master_cost_rate', N'U')"),
    )
    if not exists:
        return None
    has_price = session.scalar(
        text(
            "SELECT CASE WHEN COL_LENGTH(OBJECT_ID(N'pt.master_cost_rate'), N'price_per_hour') IS NOT NULL "
            'THEN 1 ELSE 0 END',
        ),
    )
    if not has_price:
        return None
    cat = (category_snapshot or '').strip()
    role = (role_ref or '').strip()
    exp = (experience_snapshot or '').strip().replace('\u2013', '-')
    if not cat or not role or not exp:
        return None
    side = (delivery_side or '').strip()
    if side.lower() == 'onshore':
        side = 'Onshore'
    elif side.lower() == 'offshore':
        side = 'Offshore'
    else:
        return None
    value = session.scalar(
        text(
            '''
        SELECT TOP (1) price_per_hour
        FROM pt.master_cost_rate
        WHERE delivery_side = :side
          AND LTRIM(RTRIM(category_snapshot)) = :cat
          AND LTRIM(RTRIM(role_ref)) = :role
          AND REPLACE(LTRIM(RTRIM(experience_snapshot)), NCHAR(8211), N'-') = :exp
        '''
        ),
        {'side': side, 'cat': cat, 'role': role, 'exp': exp},
    )
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def master_cost_suggestion_message(
    session: Session,
    *,
    delivery_side: str,
    category_snapshot: str | None,
    role_ref: str | None,
    experience_snapshot: str | None,
    effective_cost_rate: Decimal | None,
) -> str | None:
    """Advisory only: missing master row when draft has no effective cost (not used when rate saved)."""
    if effective_cost_rate is not None:
        return None
    master = master_cost_per_hour(
        session,
        delivery_side=delivery_side,
        category_snapshot=category_snapshot,
        role_ref=role_ref,
        experience_snapshot=experience_snapshot,
    )
    if master is None:
        return 'No Pricing Master cost rate for this category · role · experience combination'
    return None