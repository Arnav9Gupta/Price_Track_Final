import type { ApiOpportunity, ApiPricingCase } from './apiTypes';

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
  };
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