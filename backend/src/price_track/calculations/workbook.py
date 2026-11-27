"""Workbook mechanics only; these functions do not select application pricing policy."""
from decimal import Decimal, localcontext
from pydantic import BaseModel, Field, ConfigDict

class EffortInputs(BaseModel):
    model_config=ConfigDict(extra='forbid')
    people: Decimal=Field(gt=0,max_digits=9,decimal_places=2)
    months: Decimal=Field(gt=0,max_digits=9,decimal_places=2)
    hours_per_month: Decimal=Field(gt=0,max_digits=9,decimal_places=2)
    billability_pct: Decimal=Field(ge=0,le=1,max_digits=7,decimal_places=4)

def effort(inputs: EffortInputs):
    with localcontext() as ctx:
        ctx.prec=60
        hours=inputs.people*inputs.months*inputs.hours_per_month
        return dict(committed_hours=hours,billable_hours=hours*inputs.billability_pct,
                    unused_capacity_pct=(Decimal(1)-inputs.billability_pct)*100)

def require_decimal(*values):
    if any(not isinstance(x,Decimal) or not x.is_finite() for x in values):
        raise ValueError('Finite Decimal inputs required')

def workbook_row_cost(billable_hours, cost_rate):
    require_decimal(billable_hours,cost_rate)
    if min(billable_hours,cost_rate)<0:raise ValueError('Negative inputs')
    with localcontext() as ctx:
        ctx.prec=60
        return billable_hours*cost_rate

def workbook_target_revenue(cost,target_cm):
    require_decimal(cost,target_cm)
    if cost<0 or not Decimal(0)<=target_cm<Decimal(1):raise ValueError('Invalid target CM')
    with localcontext() as ctx:
        ctx.prec=60
        return cost/(1-target_cm)

def contribution_margin(cost,revenue):
    require_decimal(cost,revenue)
    if min(cost,revenue)<0:raise ValueError('Negative amounts')
    if revenue==0:return None
    with localcontext() as ctx:
        ctx.prec=60
        return (revenue-cost)/revenue
