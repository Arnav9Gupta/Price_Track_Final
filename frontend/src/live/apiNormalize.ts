import type {
  ApiCaseDashboardContext,
  ApiOpportunity,
  ApiPricingCase,
  ApiPricingCaseLiveSummary,
} from './apiTypes';

function str(value: unknown): string {
  if (value == null) return '';
  return String(value).trim();
}

function optStr(value: unknown): string | null {
  const s = str(value);
  return s || null;
}

export function normalizeApiPricingCase(raw: unknown): ApiPricingCase | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  const case_id = str(r.case_id ?? r.caseId ?? r.id);
  const opportunity_id = str(r.opportunity_id ?? r.opportunityId);
  if (!case_id || !opportunity_id) return null;
  return {
    case_id,
    case_display_id: optStr(r.case_display_id ?? r.caseDisplayId),
    opportunity_id,
    proposal_number: optStr(r.proposal_number ?? r.proposalNumber),
    case_status: str(r.case_status ?? r.caseStatus) || 'Unknown',
    created_by: str(r.created_by ?? r.createdBy),
    created_at: str(r.created_at ?? r.createdAt),
  };
}

export function normalizePricingCaseList(raw: unknown): ApiPricingCase[] {
  if (!Array.isArray(raw)) return [];
  const out: ApiPricingCase[] = [];
  for (const row of raw) {
    const item = normalizeApiPricingCase(row);
    if (item) out.push(item);
  }
  return out;
}

export function normalizeApiOpportunity(raw: unknown): ApiOpportunity | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  const opportunity_id = str(r.opportunity_id ?? r.opportunityId);
  if (!opportunity_id) return null;
  return {
    opportunity_id,
    proposal_number: optStr(r.proposal_number ?? r.proposalNumber),
    name: optStr(r.name),
    stage: optStr(r.stage),
    owner_id: optStr(r.owner_id ?? r.ownerId),
    account_name: optStr(r.account_name ?? r.accountName),
    order_value: optStr(r.order_value ?? r.orderValue),
    opportunity_type: optStr(r.opportunity_type ?? r.opportunityType),
    engagement_model: optStr(r.engagement_model ?? r.engagementModel),
    primary_capability: optStr(r.primary_capability ?? r.primaryCapability),
    sub_vertical: optStr(r.sub_vertical ?? r.subVertical),
    region: optStr(r.region),
    close_date: optStr(r.close_date ?? r.closeDate),
    owner_name: optStr(r.owner_name ?? r.ownerName),
    project_tenure: optStr(r.project_tenure ?? r.projectTenure),
  };
}

export function normalizeApiCaseDashboardContext(raw: unknown): ApiCaseDashboardContext | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  const case_id = str(r.case_id ?? r.caseId);
  if (!case_id) return null;
  const rev = r.provisional_total_revenue ?? r.provisionalTotalRevenue;
  return {
    case_id,
    draft_vertical: optStr(r.draft_vertical ?? r.draftVertical),
    draft_currency_code: optStr(r.draft_currency_code ?? r.draftCurrencyCode),
    draft_updated_at: optStr(r.draft_updated_at ?? r.draftUpdatedAt),
    tech_coe_estimator: optStr(r.tech_coe_estimator ?? r.techCoeEstimator),
    client_partner: optStr(r.client_partner ?? r.clientPartner),
    bu_head: optStr(r.bu_head ?? r.buHead),
    latest_version_number:
      r.latest_version_number != null ? Number(r.latest_version_number) : r.latestVersionNumber != null ? Number(r.latestVersionNumber) : null,
    latest_version_status: optStr(r.latest_version_status ?? r.latestVersionStatus),
    provisional_total_revenue:
      rev == null || rev === '' ? null : typeof rev === 'number' ? rev : String(rev),
    approved_quote_total_revenue: (() => {
      const q = r.approved_quote_total_revenue ?? r.approvedQuoteTotalRevenue;
      if (q == null || q === '') return null;
      return typeof q === 'number' ? q : Number(q);
    })(),
    approved_quote_version_number:
      r.approved_quote_version_number != null
        ? Number(r.approved_quote_version_number)
        : r.approvedQuoteVersionNumber != null
          ? Number(r.approvedQuoteVersionNumber)
          : null,
  };
}

export function normalizeLiveSummaryRow(raw: unknown): ApiPricingCaseLiveSummary | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  const caseRow = normalizeApiPricingCase(r.case);
  if (!caseRow) return null;
  const opportunity =
    r.opportunity == null ? null : normalizeApiOpportunity(r.opportunity) ?? null;
  const dashboard =
    r.dashboard == null ? null : normalizeApiCaseDashboardContext(r.dashboard) ?? null;
  return { case: caseRow, opportunity, dashboard };
}

export function normalizeLiveSummaryList(raw: unknown): ApiPricingCaseLiveSummary[] {
  if (!Array.isArray(raw)) return [];
  const out: ApiPricingCaseLiveSummary[] = [];
  for (const row of raw) {
    const item = normalizeLiveSummaryRow(row);
    if (item) out.push(item);
  }
  return out;
}

export function normalizeDashboardContextList(raw: unknown): ApiCaseDashboardContext[] {
  if (!Array.isArray(raw)) return [];
  const out: ApiCaseDashboardContext[] = [];
  for (const row of raw) {
    const item = normalizeApiCaseDashboardContext(row);
    if (item) out.push(item);
  }
  return out;
}

export function normalizeOpportunityList(raw: unknown): ApiOpportunity[] {
  if (!Array.isArray(raw)) return [];
  const out: ApiOpportunity[] = [];
  for (const row of raw) {
    const item = normalizeApiOpportunity(row);
    if (item) out.push(item);
  }
  return out;
}