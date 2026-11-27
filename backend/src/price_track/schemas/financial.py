from decimal import Decimal
from uuid import UUID
from typing import Literal
from pydantic import BaseModel

class EffortLine(BaseModel):
    draft_resource_id: UUID
    delivery_side: Literal['Onshore','Offshore']
    committed_hours: Decimal
    billable_hours: Decimal
    unused_capacity_pct: Decimal

class FinancialPreview(BaseModel):
    case_id: UUID
    status: Literal['blocked']='blocked'
    lines: list[EffortLine]
    regions: dict[str,dict[str,Decimal]]
    blockers: list[str]
    warnings: list[str]
    provisional_regions: dict[str,dict[str,Decimal]]|None=None
    provisional_bench_cost: Decimal|None=None
    saved_additional_cost: Decimal|None=None
    saved_cost_items: int|None=None
    provisional_total_cost: Decimal|None=None
    provisional_total_revenue: Decimal|None=None
    provisional_overall_cm_pct: Decimal|None=None
    total_cost: Decimal|None=None
    total_revenue: Decimal|None=None
    cm_pct: Decimal|None=None
    projected_onshore_gm_pct: Decimal|None=None
    projected_offshore_gm_pct: Decimal|None=None
