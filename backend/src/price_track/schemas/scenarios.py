"""Contracts limited to columns present in the supplied scenario schema."""
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from datetime import datetime
from typing import Any
from price_track.schemas.financial import FinancialPreview
from price_track.schemas.resources import ResourcePatch
from pydantic import BaseModel, ConfigDict, Field, model_validator
from price_track.schemas.resources import Rate, _ResourceRecord

class ScenarioLine(_ResourceRecord):
    # Snapshot metadata must retain exact persisted text, including whitespace.
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=False)
    scenario_resource_id: UUID | None = None
    source_draft_resource_id: UUID | None = None
    original_cost_rate: Rate | None = None
    original_price_rate: Rate | None = None
    rate_source_ref: str | None = Field(default=None,max_length=256)

    @model_validator(mode='after')
    def sql_text_lengths(self):
        for key,limit in (('category_snapshot',128),('role_ref',128),('experience_snapshot',128),('location_type',24),('notes',1000),('rate_source_ref',256),('rate_currency',3)):
            value=getattr(self,key)
            if value is not None and len(value.encode('utf-16-le'))//2>limit:
                raise ValueError(f'{key} exceeds SQL Server UTF-16 length')
        return self


class ScenarioCost(BaseModel):
    model_config=ConfigDict(extra='forbid')
    cost_type_id: UUID
    quantity: Annotated[Decimal,Field(ge=0,max_digits=18,decimal_places=4)] | None = None
    unit_cost: Annotated[Decimal,Field(ge=0,max_digits=19,decimal_places=4)] | None = None
    months: Annotated[Decimal,Field(ge=0,max_digits=18,decimal_places=4)] | None = None

    @model_validator(mode='after')
    def complete(self):
        if any(v is None for v in (self.quantity,self.unit_cost,self.months)):
            raise ValueError('Scenario cost requires a complete saved input tuple')
        return self

class ScenarioFinancialAssumptions(BaseModel):
    """Optional staged financial assumptions captured with a full scenario snapshot."""
    model_config=ConfigDict(extra='forbid')
    hours_per_month: Annotated[Decimal,Field(gt=0,max_digits=18,decimal_places=4)] | None = None
    bench_loading_pct: Annotated[Decimal,Field(ge=0,le=1,max_digits=11,decimal_places=6)] | None = None
    discount_pct: Annotated[Decimal,Field(ge=0,le=1,max_digits=11,decimal_places=6)] | None = None
    currency_code: str | None = Field(default=None,min_length=3,max_length=3)


class ScenarioCreate(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    scenario_name: str=Field(min_length=1,max_length=160)
    resource_overrides: dict[UUID,ResourcePatch]=Field(default_factory=dict,max_length=500)
    expected_draft_revision: str | None=Field(default=None,pattern=r'^[0-9a-f]{64}$')
    resources: list[ScenarioLine] | None=Field(default=None,max_length=500)
    additional_costs: list[ScenarioCost] | None=Field(default=None,max_length=7)
    financial_assumptions: ScenarioFinancialAssumptions | None = None

    @model_validator(mode='after')
    def sql_name_length(self):
        if len(self.scenario_name.encode('utf-16-le'))//2>160:
            raise ValueError('scenario_name exceeds SQL Server UTF-16 length')
        return self

    @model_validator(mode='after')
    def staging_or_overrides(self):
        if self.resources is None or type(self) is not ScenarioCreate:
            return self
        if self.resource_overrides:
            raise ValueError('resource_overrides cannot be combined with full snapshot resources')
        if not self.expected_draft_revision:
            raise ValueError('expected_draft_revision is required for snapshot capture')
        if self.additional_costs is None:
            raise ValueError('additional_costs is required for snapshot capture')
        for line in self.resources:
            if line.effective_cost_rate is None or line.effective_price_rate is None:
                side = line.delivery_side
                cat = line.category_snapshot or '—'
                role = line.role_ref or '—'
                exp = line.experience_snapshot or '—'
                raise ValueError(
                    f'{side} — {cat} {role} ({exp}): Cost $/hr and Price $/hr are required.',
                )
        return self

class ScenarioSave(ScenarioCreate):
    resource_overrides: dict[UUID,ResourcePatch]=Field(default_factory=dict,max_length=0)
    expected_revision: str=Field(pattern=r'^[0-9a-f]{64}$')
    resources: list[ScenarioLine]=Field(max_length=500)
    additional_costs: list[ScenarioCost]=Field(max_length=7)

class RevisionRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    expected_revision: str=Field(pattern=r'^[0-9a-f]{64}$')

class ScenarioHeader(BaseModel):
    scenario_id: UUID
    case_id: UUID
    draft_id: UUID
    scenario_name: str
    scenario_kind: Literal['Base','LegacyBase','Saved']
    input_fingerprint: str
    created_by: UUID
    created_at: datetime
    deleted_at: datetime | None = None
    captured_draft_revision: str | None = None
    snapshot_contract_version: int | None = None

class ScenarioView(ScenarioHeader):
    revision: str
    resources: list[ScenarioLine]
    additional_costs: list[dict[str,Any]]
    last_modified_at: datetime | None
    snapshot_contract: str
    financial_preview: FinancialPreview | None = None
    financial_blockers: list[str]
    stored_result: dict[str,Any]
    current_draft_revision: str
    stale: bool

class ScenarioComparison(BaseModel):
    left: dict[str,Any]
    right: dict[str,Any]
    resources: list[dict[str,Any]]
    financial_differences: dict[str,Any] | None = None
    comparison_blockers: list[str]
