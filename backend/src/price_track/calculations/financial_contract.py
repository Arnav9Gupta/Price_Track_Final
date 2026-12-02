"""Unified financial contract helpers (COLA, discount, regional CM, vertical GM)."""
from __future__ import annotations

from decimal import Decimal, localcontext

from price_track.calculations.workbook import contribution_margin, require_decimal

PROJECTED_ONSHORE_GM = Decimal('0.35')
PROJECTED_OFFSHORE_GM = Decimal('0.40')


def regional_cm(resource_cost: Decimal, revenue: Decimal) -> Decimal | None:
    """Resource-only CM for a delivery side (excludes bench and additional costs)."""
    require_decimal(resource_cost, revenue)
    return contribution_margin(resource_cost, revenue)


def apply_cola_and_discount(
    base_revenue: Decimal,
    *,
    cola_fraction: Decimal | None,
    discount_fraction: Decimal | None,
) -> tuple[Decimal, list[str]]:
    """COLA before discount on resource revenue only; fractions are 0–1 decimals."""
    require_decimal(base_revenue)
    warnings: list[str] = []
    with localcontext() as ctx:
        ctx.prec = 60
        uplifted = base_revenue
        if cola_fraction is not None:
            require_decimal(cola_fraction)
            if cola_fraction < 0:
                warnings.append('Negative COLA fraction ignored')
            elif cola_fraction > 0:
                uplifted = base_revenue * (Decimal(1) + cola_fraction)
        net = uplifted
        if discount_fraction is not None:
            require_decimal(discount_fraction)
            if discount_fraction < 0 or discount_fraction > 1:
                warnings.append('Discount fraction out of range; ignored')
            elif discount_fraction > 0:
                net = uplifted * (Decimal(1) - discount_fraction)
        return net, warnings


def actual_gm_pct(contribution_margin_pct: Decimal | None, normalized_ratio: Decimal | None) -> Decimal | None:
    """Actual GM = CM × normalized GM ratio when both are configured."""
    if contribution_margin_pct is None or normalized_ratio is None:
        return None
    require_decimal(contribution_margin_pct, normalized_ratio)
    if normalized_ratio < 0:
        return None
    with localcontext() as ctx:
        ctx.prec = 60
        return contribution_margin_pct * normalized_ratio


def is_renewal_opportunity(opportunity_type: str | None) -> bool:
    if not opportunity_type:
        return False
    return opportunity_type.strip().lower().startswith('renewal')


def fixed_overhead_warning(effective_cost: Decimal, original_saved_cost: Decimal | None) -> str | None:
    if original_saved_cost is None:
        return 'Fixed overhead baseline (original saved cost) unavailable'
    require_decimal(effective_cost, original_saved_cost)
    threshold = original_saved_cost * Decimal('0.5')
    if effective_cost <= threshold:
        return f'Effective cost at or below 50% of original saved cost (threshold {threshold})'
    return None