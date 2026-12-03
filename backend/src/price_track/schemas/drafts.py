from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field


class SaveDraftRequest(BaseModel):
    expected_revision: str = Field(pattern=r'^[0-9a-fA-F]{64}$')


class SavedCalculationResult(BaseModel):
    saved_revision: str | None = None
    saved_at: datetime | None = None
    financial_preview: dict[str, Any] | None = None
    available: bool = False
    source: Literal['case_event', 'version_provisional', 'base_scenario', 'unavailable'] = 'unavailable'


class SaveDraftResult(BaseModel):
    draft_id: UUID
    saved_revision: str
    saved_at: datetime
    saved_by: UUID
    base_scenario_captured: bool | None = None
    saved_calculation: SavedCalculationResult | None = None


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


class WorkingDraftReopenResult(DraftRevisionResult):
    revised: bool = False
