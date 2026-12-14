from decimal import Decimal
from uuid import UUID
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator

from price_track.calculations.approved_core import BENCH_RATE
from price_track.calculations.financial_assumptions import fin03_mandatory_bench_policy_enabled


class Opportunity(BaseModel):
    opportunity_id: str
    proposal_number: str | None = None
    name: str | None = None
    stage: str | None = None
    owner_id: str | None = None
    account_name: str | None = None
    order_value: str | None = None
    opportunity_type: str | None = None
    engagement_model: str | None = None
    primary_capability: str | None = None
    sub_vertical: str | None = None
    region: str | None = None
    close_date: date | None = None
    owner_name: str | None = None
    project_tenure: str | None = None


class CaseDashboardContext(BaseModel):
    case_id: UUID
    draft_vertical: str | None = None
    draft_currency_code: str | None = None
    draft_updated_at: datetime | None = None
    tech_coe_estimator: str | None = None
    client_partner: str | None = None
    bu_head: str | None = None
    latest_version_number: int | None = None
    latest_version_status: str | None = None
    provisional_total_revenue: Decimal | None = None
    approved_quote_total_revenue: Decimal | None = None
    approved_quote_version_number: int | None = None

class CreateCase(BaseModel):
    model_config = ConfigDict(extra='forbid')
    opportunity_id: str = Field(min_length=1, max_length=64, pattern=r'^\S(?:.*\S)?$')
    currency_code: str = Field(pattern=r'^[A-Z]{3}$')
    hours_per_month: Decimal = Field(gt=0, le=744, decimal_places=2)
    bench_loading_pct: Decimal = Field(ge=0, le=1, decimal_places=4)

    @field_validator('bench_loading_pct')
    @classmethod
    def bench_matches_fin03_policy(cls, value: Decimal) -> Decimal:
        if fin03_mandatory_bench_policy_enabled() and value != BENCH_RATE:
            raise ValueError(
                'bench_loading_pct must be 0.05 (FIN-03 approved Step 6E fixed bench loading policy)',
            )
        return value

class PricingCase(BaseModel):
    case_id: UUID
    case_display_id: str | None = None
    opportunity_id: str
    proposal_number: str | None
    case_status: str
    created_by: UUID
    created_at: datetime


class PricingCaseLiveSummary(BaseModel):
    case: PricingCase
    opportunity: Opportunity | None = None
    dashboard: CaseDashboardContext | None = None
