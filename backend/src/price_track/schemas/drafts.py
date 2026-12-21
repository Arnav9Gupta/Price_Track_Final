from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field


class SaveDraftRequest(BaseModel):
    expected_revision: str = Field(pattern=r'^[0-9a-fA-F]{64}$')
    bench_loading_pct: Decimal | None = Field(default=None, ge=0, le=1, max_digits=11, decimal_places=6)


class SavedCalculationResult(BaseModel):
    saved_revision: str | None = None
    saved_at: datetime | None = None
    financial_preview: dict[str, Any] | None = None
    available: bool = False
    source: Literal[
        'case_event',
        'version_provisional',
        'base_scenario',
        'persisted_draft_graph',
        'unavailable',
    ] = 'unavailable'


class SaveDraftResult(BaseModel):
    draft_id: UUID
    saved_revision: str
    saved_at: datetime
    saved_by: UUID
    base_scenario_captured: bool | None = None
    saved_calculation: SavedCalculationResult | None = None
    logical_working_version_number: int | None = None
    latest_captured_version_number: int | None = None
    latest_captured_version_status: str | None = None


class DraftRevisionResult(BaseModel):
    draft_id: UUID
    current_revision: str
    draft_status: str
    resources_writable: bool
    effective_rates_writable: bool
    reopen_permitted: bool = False
    reopen_block_reason: str | None = None
    draft_saved_at: datetime | None = None
    saved_revision: str | None = None
    saved_calculation: SavedCalculationResult | None = None
    logical_working_version_number: int | None = None
    latest_captured_version_number: int | None = None
    latest_captured_version_status: str | None = None
    bench_loading_pct: Decimal | None = None
    hours_per_month: Decimal | None = None


class WorkingDraftReopenResult(DraftRevisionResult):
    revised: bool = False


class CreateRevisionRequest(BaseModel):
    source_version_number: int = Field(ge=1)


class CreateRevisionResult(BaseModel):
    case_id: UUID
    draft_id: UUID
    draft_status: str
    current_revision: str
    logical_version_number: int
    source_version_number: int
    resources_writable: bool
    effective_rates_writable: bool
    revised: bool = True
    case_status: str
