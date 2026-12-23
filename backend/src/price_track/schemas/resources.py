from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StrictBool, computed_field, field_validator, model_validator

from price_track.policies.resource_estimation_dropdowns import (
    normalize_experience_snapshot,
    validate_resource_dropdown_fields,
)

Quantity = Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=2)]
Fraction = Annotated[Decimal, Field(ge=0, le=1, max_digits=7, decimal_places=4)]
Rate = Annotated[Decimal, Field(ge=0, max_digits=19, decimal_places=6)]


class _ResourceRecord(BaseModel):
    """Database-facing resource fields (reads allow legacy estimation labels)."""

    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    delivery_side: Literal['Onshore', 'Offshore']
    category_snapshot: str | None = Field(default=None, max_length=128)
    role_ref: str = Field(min_length=1, max_length=128)
    experience_snapshot: str | None = Field(default=None, max_length=128)
    location_type: str | None = Field(default=None, max_length=24)
    people: Quantity
    months: Quantity
    billability_pct: Fraction
    unused_capacity_covered: StrictBool
    effective_cost_rate: Rate | None = None
    effective_price_rate: Rate | None = None
    rate_source_ref: str | None = Field(default=None, max_length=256)
    rate_currency: str | None = Field(default=None, pattern=r'^[A-Z]{3}$')
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator('experience_snapshot', mode='before')
    @classmethod
    def normalize_experience(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if not isinstance(value, str):
            return value
        return normalize_experience_snapshot(value)


class ResourceCreate(_ResourceRecord):
    @model_validator(mode='after')
    def live_dropdown_values(self):
        validate_resource_dropdown_fields(
            category_snapshot=self.category_snapshot,
            role_ref=self.role_ref,
            experience_snapshot=self.experience_snapshot,
        )
        return self


class ResourcePatch(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    delivery_side: Literal['Onshore', 'Offshore'] | None = None
    category_snapshot: str | None = Field(default=None, max_length=128)
    role_ref: str | None = Field(default=None, min_length=1, max_length=128)
    experience_snapshot: str | None = Field(default=None, max_length=128)
    location_type: str | None = Field(default=None, max_length=24)
    people: Quantity | None = None
    months: Quantity | None = None
    billability_pct: Fraction | None = None
    unused_capacity_covered: StrictBool | None = None
    effective_cost_rate: Rate | None = None
    effective_price_rate: Rate | None = None
    rate_source_ref: str | None = Field(default=None, max_length=256)
    rate_currency: str | None = Field(default=None, pattern=r'^[A-Z]{3}$')
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator('experience_snapshot', mode='before')
    @classmethod
    def normalize_experience_patch(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if not isinstance(value, str):
            return value
        return normalize_experience_snapshot(value)

    @model_validator(mode='after')
    def required_fields_not_null(self):
        for key in ('delivery_side', 'role_ref', 'people', 'months', 'billability_pct', 'unused_capacity_covered'):
            if key in self.model_fields_set and getattr(self, key) is None:
                raise ValueError(f'{key} cannot be null')
        return self

    @model_validator(mode='after')
    def live_dropdown_values_patch(self):
        validate_resource_dropdown_fields(
            category_snapshot=self.category_snapshot if 'category_snapshot' in self.model_fields_set else None,
            role_ref=self.role_ref if 'role_ref' in self.model_fields_set else None,
            experience_snapshot=self.experience_snapshot
            if 'experience_snapshot' in self.model_fields_set
            else None,
        )
        return self


class MasterCostRateLookupResponse(BaseModel):
    delivery_side: Literal['Onshore', 'Offshore']
    category_snapshot: str
    role_ref: str
    experience_snapshot: str
    cost_per_hour: Rate
    price_per_hour: Rate | None = None
    rate_source_ref: str = 'Pricing Master'
    master_match_count: int = Field(ge=1, le=1)


class ResourceResponse(_ResourceRecord):
    """GET responses must not reject legacy SQL values (validation applies on create/patch only)."""

    draft_resource_id: UUID
    draft_id: UUID
    original_cost_rate: Rate | None = None
    original_price_rate: Rate | None = None

    @computed_field
    @property
    def unused_capacity_pct(self) -> Decimal:
        return (Decimal(1) - self.billability_pct) * 100