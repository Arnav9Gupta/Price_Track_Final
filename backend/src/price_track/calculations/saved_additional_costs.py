"""Pure committed-cost aggregation; staged values never enter this module."""
from decimal import Decimal, localcontext
from price_track.calculations.workbook import require_decimal

APPROVED_COST_CODES = frozenset({'PT5B_1','PT5B_2','PT5B_3','PT5B_4'})


def aggregate_saved_costs(rows):
    """Return (saved amount, count); raise for inconsistent commit metadata.

    Empty input is a valid zero only after the repository query succeeds.
    """
    total = Decimal(0)
    count = 0
    with localcontext() as ctx:
        ctx.prec = 60
        for row in rows:
            if row['cost_code'] not in APPROVED_COST_CODES:
                continue
            values = (row['committed_total_cost'], row['saved_by'], row['saved_at'])
            if all(value is None for value in values):
                continue  # staged-only / not saved
            if any(value is None for value in values):
                raise ValueError('Incomplete committed Additional Cost metadata')
            amount = row['committed_total_cost']
            require_decimal(amount)
            if amount < 0:
                raise ValueError('Negative committed Additional Cost')
            total += amount
            count += 1
    return total, count
