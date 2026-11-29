/** Shapes verified against FastAPI Pydantic schemas (offline). */

export type ApiOpportunity = {
  opportunity_id: string;
  proposal_number: string | null;
  name: string | null;
  stage: string | null;
  owner_id: string | null;
};

export type ApiPricingCase = {
  case_id: string;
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
  provisional_overall_cm_pct: string | null;
  provisional_bench_cost?: string | null;
};

export type ApiDraftRevision = {
  draft_id: string;
  current_revision: string;
};