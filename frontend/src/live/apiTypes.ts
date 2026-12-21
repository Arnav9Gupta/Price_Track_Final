/** Shapes verified against FastAPI Pydantic schemas (offline). */

export type ApiOpportunity = {
  opportunity_id: string;
  proposal_number: string | null;
  name: string | null;
  stage: string | null;
  owner_id: string | null;
  account_name?: string | null;
  order_value?: string | null;
  opportunity_type?: string | null;
  engagement_model?: string | null;
  primary_capability?: string | null;
  sub_vertical?: string | null;
  region?: string | null;
  close_date?: string | null;
  owner_name?: string | null;
  project_tenure?: string | null;
};

export type ApiPricingCaseLiveSummary = {
  case: ApiPricingCase;
  opportunity?: ApiOpportunity | null;
  dashboard?: ApiCaseDashboardContext | null;
};

export type ApiCaseDashboardContext = {
  case_id: string;
  draft_vertical?: string | null;
  draft_currency_code?: string | null;
  draft_updated_at?: string | null;
  tech_coe_estimator?: string | null;
  client_partner?: string | null;
  bu_head?: string | null;
  latest_version_number?: number | null;
  latest_version_status?: string | null;
  provisional_total_revenue?: string | number | null;
  approved_quote_total_revenue?: string | number | null;
  approved_quote_version_number?: number | null;
};

export type ApiPricingCase = {
  case_id: string;
  case_display_id?: string | null;
  opportunity_id: string;
  proposal_number: string | null;
  case_status: string;
  created_by: string;
  created_at: string;
};

export type ApiResource = {
  draft_resource_id: string;
  draft_id: string;
  delivery_side: 'Onshore' | 'Offshore';
  category_snapshot?: string | null;
  role_ref: string;
  experience_snapshot: string | null;
  location_type: string | null;
  people: string | number;
  months: string | number;
  billability_pct: string | number;
  unused_capacity_covered: boolean;
  effective_cost_rate: string | null;
  effective_price_rate: string | null;
  rate_currency: string | null;
  notes: string | null;
  original_cost_rate?: string | null;
  original_price_rate?: string | null;
  rate_source_ref?: string | null;
};

export type ApiAdditionalCost = {
  cost_type_id: string;
  cost_code: string;
  cost_item_name: string;
  fixed_notes: string | null;
  quantity: string | null;
  unit_cost: string | null;
  months: string | null;
  committed_total_cost: string | null;
  saved_by: string | null;
  saved_at: string | null;
};

export type ApiVersionColaSnapshot = {
  version_cola_id?: string;
  version_id?: string;
  version_number?: number | null;
  region_snapshot?: string | null;
  cola_pct?: number | string | null;
  cola_pct_display?: number | null;
  cola_pct_invalid?: boolean;
  cola_pct_invalid_reason?: string | null;
  set_by?: string;
};

export type ApiPricingVersion = {
  version_id: string;
  version_number: number;
  version_status: string;
  approved_at: string | null;
  source_draft_id: string | null;
  captured_draft_revision: string | null;
};

export type ApiFinancialPreview = {
  case_id: string;
  status: string;
  blockers: string[];
  warnings: string[];
  total_cost: string | null;
  total_revenue: string | null;
  cm_pct: string | null;
  provisional_total_cost: string | null;
  provisional_total_revenue: string | null;
  provisional_base_revenue?: string | null;
  provisional_net_revenue?: string | null;
  cola_fraction_applied?: string | null;
  discount_fraction_applied?: string | null;
  provisional_overall_cm_pct: string | null;
  provisional_onshore_cm_pct?: string | null;
  provisional_offshore_cm_pct?: string | null;
  actual_onshore_gm_pct?: string | null;
  actual_offshore_gm_pct?: string | null;
  actual_overall_gm_pct?: string | null;
  quote_blockers?: string[];
  provisional_bench_cost?: string | null;
  provisional_bench_base_cost?: string | null;
  provisional_chargeable_unused_cost?: string | null;
  saved_additional_cost?: string | number | null;
  provisional_regions?: Record<
    string,
    { resource_cost?: string | number | null; revenue?: string | number | null }
  > | null;
  projected_onshore_gm_pct?: string | number | null;
  projected_offshore_gm_pct?: string | number | null;
};

export type ApiDraftRevision = {
  draft_id: string;
  current_revision: string;
  draft_status?: string;
  resources_writable?: boolean;
  effective_rates_writable?: boolean;
  bench_loading_pct?: string | number | null;
  hours_per_month?: string | number | null;
};

export type ApiScenarioHeader = {
  scenario_id: string;
  case_id: string;
  draft_id: string;
  scenario_name: string;
  scenario_kind: 'Base' | 'LegacyBase' | 'Saved';
  input_fingerprint: string;
  created_by: string;
  created_at: string;
  deleted_at: string | null;
  captured_draft_revision: string | null;
  snapshot_contract_version: number | null;
};

export type ApiScenarioResource = ApiResource & {
  scenario_resource_id?: string | null;
  source_draft_resource_id?: string | null;
};

export type ApiScenarioView = ApiScenarioHeader & {
  revision: string;
  resources: ApiScenarioResource[];
  additional_costs: Array<Record<string, unknown>>;
  last_modified_at: string | null;
  snapshot_contract: string;
  financial_preview: ApiFinancialPreview | null;
  financial_blockers: string[];
  stored_result: Record<string, unknown>;
  current_draft_revision: string;
  stale: boolean;
};

export type ApiScenarioComparison = {
  left: Record<string, unknown>;
  right: Record<string, unknown>;
  resources: Array<Record<string, unknown>>;
  financial_differences: Record<string, { left: unknown; right: unknown; difference: unknown }> | null;
  comparison_blockers: string[];
};