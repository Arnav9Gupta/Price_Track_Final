from decimal import Decimal
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, Field

from price_track.schemas.resources import ResourceCreate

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
    provisional_bench_base_cost: Decimal|None=None
    provisional_chargeable_unused_cost: Decimal|None=None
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
    provisional_onshore_cm_pct: Decimal|None=None
    provisional_offshore_cm_pct: Decimal|None=None
    provisional_base_revenue: Decimal|None=None
    provisional_net_revenue: Decimal|None=None
    cola_fraction_applied: Decimal|None=None
    discount_fraction_applied: Decimal|None=None
    actual_onshore_gm_pct: Decimal|None=None
    actual_offshore_gm_pct: Decimal|None=None
    actual_overall_gm_pct: Decimal|None=None
    project_vertical: str | None = None
    project_vertical_source: str | None = None
    gm_onshore_ratio: Decimal | None = None
    gm_offshore_ratio: Decimal | None = None
    gm_overall_ratio: Decimal | None = None
    quote_blockers: list[str] = Field(default_factory=list)


class StagedResourceLine(ResourceCreate):
    draft_resource_id: UUID | None = None


class FinancialCalculateRequest(BaseModel):
    """Staged workspace inputs — does not persist resources or costs."""

    hours_per_month: Decimal | None = Field(default=None, gt=0, max_digits=9, decimal_places=2)
    bench_loading_pct: Decimal | None = Field(default=None, ge=0, le=1, max_digits=11, decimal_places=6)
    resources: list[StagedResourceLine] = Field(min_length=0)
