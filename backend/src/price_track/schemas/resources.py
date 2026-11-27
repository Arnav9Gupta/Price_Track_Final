from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StrictBool, computed_field, model_validator

Quantity = Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=2)]
Fraction = Annotated[Decimal, Field(ge=0, le=1, max_digits=7, decimal_places=4)]
Rate = Annotated[Decimal, Field(ge=0, max_digits=19, decimal_places=6)]

class ResourceCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    delivery_side: Literal['Onshore','Offshore']
    role_ref: str = Field(min_length=1,max_length=128)
    experience_snapshot: str | None = Field(default=None,max_length=128)
    location_type: str | None = Field(default=None,max_length=24)
    people: Quantity
    months: Quantity
    billability_pct: Fraction
    unused_capacity_covered: StrictBool
    effective_cost_rate: Rate | None = None
    effective_price_rate: Rate | None = None
    rate_currency: str | None = Field(default=None,pattern=r'^[A-Z]{3}$')
    notes: str | None = Field(default=None,max_length=1000)

class ResourcePatch(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    delivery_side: Literal['Onshore','Offshore'] | None = None
    role_ref: str | None = Field(default=None,min_length=1,max_length=128)
    experience_snapshot: str | None = Field(default=None,max_length=128)
    location_type: str | None = Field(default=None,max_length=24)
    people: Quantity | None = None
    months: Quantity | None = None
    billability_pct: Fraction | None = None
    unused_capacity_covered: StrictBool | None = None
    effective_cost_rate: Rate | None = None
    effective_price_rate: Rate | None = None
    rate_currency: str | None = Field(default=None,pattern=r'^[A-Z]{3}$')
    notes: str | None = Field(default=None,max_length=1000)

    @model_validator(mode='after')
    def required_fields_not_null(self):
        for key in ('delivery_side','role_ref','people','months','billability_pct','unused_capacity_covered'):
            if key in self.model_fields_set and getattr(self,key) is None:
                raise ValueError(f'{key} cannot be null')
        return self

class ResourceResponse(ResourceCreate):
    draft_resource_id: UUID
    draft_id: UUID
    original_cost_rate: Rate | None = None
    original_price_rate: Rate | None = None
    rate_source_ref: str | None = None

    @computed_field
    @property
    def unused_capacity_pct(self) -> Decimal:
        return (Decimal(1)-self.billability_pct)*100
