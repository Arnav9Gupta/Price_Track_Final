"""Read-only governance route selection. Never converts projected CM into achieved GM."""
from decimal import Decimal

from fastapi import HTTPException

from price_track.policies.governance_band import inclusive_bit, normalize_governance_band, normalize_governance_bands


def select_band(bands, revenue, gm):
    """Fail closed on overlaps, missing bounds, and missing achieved GM."""
    if revenue is None or gm is None:
        raise HTTPException(409, 'Verified revenue and GM are required for governance')
    revenue, gm = Decimal(str(revenue)), Decimal(str(gm))
    if not revenue.is_finite() or not gm.is_finite() or revenue < 0:
        raise HTTPException(409, 'Invalid governance inputs')

    def includes(value, lower, upper, lower_closed=True, upper_closed=True):
        return ((lower is None or (value >= lower if lower_closed else value > lower))
                and (upper is None or (value <= upper if upper_closed else value < upper)))

    def includes_gm(value, row):
        band = normalize_governance_band(row)
        gmin = band.get('gm_min')
        gmax = band.get('gm_max')
        gmin_inclusive = inclusive_bit(band.get('gm_min_inclusive'), True)
        gmax_inclusive = inclusive_bit(band.get('gm_max_inclusive'), True)
        if gmin is not None and not includes(value, gmin, None, gmin_inclusive, True):
            return False
        if gmax is not None and not includes(value, None, gmax, True, gmax_inclusive):
            return False
        return True

    normalized = normalize_governance_bands([dict(r) for r in bands])
    matches = []
    for row in normalized:
        if includes(revenue, row['revenue_min'], row['revenue_max'],
                    inclusive_bit(row.get('min_inclusive'), True),
                    inclusive_bit(row.get('max_inclusive'), True)) and includes_gm(gm, row):
            matches.append(row)
    if len(matches) != 1:
        raise HTTPException(409, 'Governance configuration has a missing or ambiguous route')
    return matches[0]


def validate_approvers(rows):
    """A route is displayable only if its ordered role contract is unambiguous."""
    if not rows or any(r['sequence_number'] is None or not r['approver_role_key']
                       or str(r['approval_mode']).casefold() not in ('all', 'any', 'sequential')
                       for r in rows):
        raise HTTPException(409, 'Governance approver order or mode is unresolved')
    if len({r['approver_role_key'] for r in rows}) != len(rows):
        raise HTTPException(409, 'Duplicate governance approver role')
    return sorted(rows, key=lambda r: (r['sequence_number'], r['approver_role_key']))
