from typing import Any

from pydantic import BaseModel, Field


class AdministrationMeta(BaseModel):
    areas: list[str]
    can_edit: bool
    read_only: bool


class AdministrationUserRow(BaseModel):
    user_id: str
    name: str
    email: str
    role: str
    role_keys: list[str]
    scope: str
    financial_permission: str


class UsersAccessPayload(BaseModel):
    financial_permission_keys: list[str]
    financial_keys_unverified: bool
    users: list[AdministrationUserRow]
    can_edit: bool = False


class FinancialPermissionUpdate(BaseModel):
    user_id: str
    granted: bool


class FinancialPermissionSave(BaseModel):
    updates: list[FinancialPermissionUpdate]


class AssignmentSaveRow(BaseModel):
    case_id: str
    tech_coe_user_id: str | None = None
    bu_head_user_id: str | None = None


class AssignmentSave(BaseModel):
    rows: list[AssignmentSaveRow]
    confirm_pending: bool = False


class AssignmentCandidate(BaseModel):
    user_id: str
    name: str


class CaseAssignmentRow(BaseModel):
    case_id: str
    case_display_id: str | None = None
    proposal_number: int | str | None = None
    tech_coe_name: str | None = None
    bu_head_name: str | None = None
    client_partner_name: str | None = None
    sales_name: str | None = None


class AssignmentsPayload(BaseModel):
    cases: list[CaseAssignmentRow]
    tech_coe_candidates: list[AssignmentCandidate] = Field(default_factory=list)
    bu_head_candidates: list[AssignmentCandidate] = Field(default_factory=list)
    read_only: bool = True
    can_edit: bool = False


class MasterRateRow(BaseModel):
    category: str
    role: str
    experience: str
    cost_per_hour: str | None = None
    price_per_hour: str | None = None


class ColaRow(BaseModel):
    region: str | None = None
    cola_pct: float | None = None
    set_by: str
    cola_rule_id: str | None = None
    rule_version: int | None = None
    effective_from: str | None = None
    effective_to: str | None = None


class PricingMasterPayload(BaseModel):
    master_table: str | None = None
    configured: bool
    delivery_side: str = 'Onshore'
    rates: list[MasterRateRow]
    cola_table: str | None = None
    cola: list[ColaRow]
    read_only: bool = True
    can_edit: bool = False
    cola_can_edit: bool = False


class MasterRateSaveRow(BaseModel):
    category: str
    role: str
    experience: str
    cost_per_hour: str | None = None
    price_per_hour: str | None = None


class MasterRateSave(BaseModel):
    delivery_side: str
    rates: list[MasterRateSaveRow]


class ColaSaveRow(BaseModel):
    region: str
    cola_pct: float
    expected_cola_rule_id: str | None = None


class ColaSave(BaseModel):
    rules: list[ColaSaveRow]


class RegionalColaMasterRow(BaseModel):
    region: str
    pct: float | None = None
    by: str
    effective: str | None = None
    annual: str | None = None
    cola_rule_id: str | None = None
    rule_version: int | None = None
    effective_from: str | None = None
    effective_to: str | None = None


class RegionalColaMasterPayload(BaseModel):
    rules: list[RegionalColaMasterRow]
    read_only: bool = True
    master_configured: bool = False


class VerticalGmMasterRow(BaseModel):
    project_vertical: str
    onshore_gm_ratio: float | None = None
    offshore_gm_ratio: float | None = None
    overall_gm_ratio: float | None = None
    vertical_gm_ratio_id: str | None = None
    configured: bool = False


class VerticalGmMasterPayload(BaseModel):
    rows: list[VerticalGmMasterRow]
    read_only: bool = True
    can_edit: bool = False
    master_configured: bool = False
    roster_unverified: bool = False
    derivation_note: str | None = None


class VerticalGmSaveRow(BaseModel):
    project_vertical: str
    onshore_gm_ratio: float
    offshore_gm_ratio: float
    overall_gm_ratio: float


class VerticalGmSave(BaseModel):
    rows: list[VerticalGmSaveRow]


class ApprovalBandRow(BaseModel):
    opportunity_value: str
    gm_condition: str
    sequence: str
    source: str


class DeliveryMarginRow(BaseModel):
    location: str
    cm_target_pct: float
    expected_gm_pct: float
    source: str


class ApprovalPolicyPayload(BaseModel):
    value_basis: str
    reference_bands: list[ApprovalBandRow]
    verified_bands: list[ApprovalBandRow]
    governance_active: bool
    governance_versions: list[dict[str, Any]] = Field(default_factory=list)
    delivery_margins: list[DeliveryMarginRow]
    read_only: bool = True
    discrepancy_note: str | None = None


class DataImportPayload(BaseModel):
    salesforce_database: str
    price_track_database: str
    status: str
    import_trigger_available: bool
    salesforce_opportunity_rows: int | None = None
    pricing_case_rows: int | None = None
    import_log_table: str | None = None
    last_import_at: str | None = None


class SystemStatusComponent(BaseModel):
    component: str
    status: str
    kind: str


class SystemStatusPayload(BaseModel):
    components: list[SystemStatusComponent]
    read_only: bool = True


class AuditEventRow(BaseModel):
    occurred_at: str | None = None
    case_display_id: str | None = None
    case_id: str | None = None
    actor_user_id: str | None = None
    actor_name: str | None = None
    event_type: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class AuditPayload(BaseModel):
    events: list[AuditEventRow]
    read_only: bool = True
    export_supported: bool = False