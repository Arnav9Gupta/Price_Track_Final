from decimal import Decimal
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class Opportunity(BaseModel):
    opportunity_id: str
    proposal_number: str | None = None
    name: str | None = None
    stage: str | None = None
    owner_id: str | None = None

class CreateCase(BaseModel):
    model_config = ConfigDict(extra='forbid')
    opportunity_id: str = Field(min_length=1, max_length=64, pattern=r'^\S(?:.*\S)?$')
    currency_code: str = Field(pattern=r'^[A-Z]{3}$')
    hours_per_month: Decimal = Field(gt=0, le=744, decimal_places=2)
    bench_loading_pct: Decimal = Field(ge=0, le=1, decimal_places=4)

class PricingCase(BaseModel):
    case_id: UUID
    opportunity_id: str
    proposal_number: str | None
    case_status: str
    created_by: UUID
    created_at: datetime
