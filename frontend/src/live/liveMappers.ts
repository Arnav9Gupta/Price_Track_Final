import { odcDefaults } from '../domain/odc';
import { liveOdcDefaults } from './liveOdc';
import { normalizeLiveExperience } from './liveResourceOptions';
import { mapSalesforceOpportunityTypeToRateCard } from './liveRateCardType';
import type { OdcRow, PricingCase, ResourceRow, Version } from '../domain/types';
import type {
  ApiAdditionalCost,
  ApiCaseDashboardContext,
  ApiFinancialPreview,
  ApiOpportunity,
  ApiPricingCase,
  ApiPricingVersion,
  ApiResource,
} from './apiTypes';

const UNAVAIL = '—';

/** FastAPI returns a JSON array of ResourceResponse objects (not wrapped). */
export function parseResourceList(value: unknown): ApiResource[] {
  if (Array.isArray(value)) return value as ApiResource[];
  return [];
}

function billabilityPercent(raw: string | number | null | undefined): string {
  const value = Number(raw);
  if (!Number.isFinite(value)) return '';
  const pct = value > 0 && value <= 1 ? value * 100 : value;
  return String(Math.round(pct));
}

export function mapResourceRow(row: ApiResource): ResourceRow {
  return {
    id: String(row.draft_resource_id),
    cat: row.category_snapshot ?? '',
    role: row.role_ref,
    roleLabel: row.role_ref,
    exp: normalizeLiveExperience(row.experience_snapshot),
  // Preserve full numeric precision in workspace state (rounding is display-only in ResourceTable).
    ppl: row.people != null ? String(row.people) : '',
    mo: row.months != null ? String(row.months) : '',
    bill: billabilityPercent(row.billability_pct as string | number),
    notes: row.notes ?? '',
    covered: row.unused_capacity_covered ? 'Yes' : 'No',
    location: row.location_type ?? '',
    source: row.rate_source_ref ?? undefined,
    rateSnapshot: (() => {
      const cost =
        row.effective_cost_rate != null
          ? Number(row.effective_cost_rate)
          : row.original_cost_rate != null
            ? Number(row.original_cost_rate)
            : null;
      const price =
        row.effective_price_rate != null
          ? Number(row.effective_price_rate)
          : row.original_price_rate != null
            ? Number(row.original_price_rate)
            : null;
      const hasCost = cost != null && Number.isFinite(cost);
      const hasPrice = price != null && Number.isFinite(price);
      if (!hasCost && !hasPrice) return undefined;
      const originalCost =
        row.original_cost_rate != null && Number.isFinite(Number(row.original_cost_rate))
          ? Number(row.original_cost_rate)
          : undefined;
      return {
        ...(hasCost ? { cost } : {}),
        ...(hasPrice ? { price } : {}),
        ...(originalCost != null ? { originalCost } : {}),
      } as ResourceRow['rateSnapshot'];
    })(),
    originalSavedCost:
      row.original_cost_rate != null && Number.isFinite(Number(row.original_cost_rate))
        ? Number(row.original_cost_rate)
        : undefined,
  };
}

const PT5B_ODC_ORDER = ['PT5B_1', 'PT5B_2', 'PT5B_3', 'PT5B_4'] as const;

export function mapAdditionalCosts(rows: ApiAdditionalCost[]): OdcRow[] {
  const defaults = liveOdcDefaults();
  const byCode = new Map(rows.map((r) => [r.cost_code, r]));
  return defaults.map((d, index) => {
    const row = byCode.get(PT5B_ODC_ORDER[index] ?? '') ?? byCode.get(d.category ?? '');
    if (!row) return { ...d };
    return {
      ...d,
      item: row.cost_item_name ?? d.item,
      category: row.cost_code,
      costTypeId: row.cost_type_id,
      quantity: row.quantity != null && row.quantity !== '' ? String(row.quantity) : '',
      unitCost: row.unit_cost != null && row.unit_cost !== '' ? String(row.unit_cost) : '',
      months: row.months != null && row.months !== '' ? String(row.months) : '',
      notes: row.fixed_notes ?? d.notes,
    };
  });
}

/** Working-draft resources always hydrate into a single live version (not approved snapshots). */
function workingDraftVersion(
  versions: ApiPricingVersion[],
  on: ResourceRow[],
  off: ResourceRow[],
  costs: OdcRow[],
  financial: ApiFinancialPreview | null,
): Version {
  const header = versions[0];
  const n =
    header?.version_number != null
      ? header.version_number + 1
      : Math.max(1, ...versions.map((v) => v.version_number ?? 0), 1);
  const state = 'Working Draft';
  const savedRes =
    financial && financial.provisional_total_revenue != null
      ? {
          cost: financial.provisional_total_cost != null ? Number(financial.provisional_total_cost) : null,
          rev: Number(financial.provisional_total_revenue),
          cm:
            financial.provisional_overall_cm_pct != null
              ? Number(financial.provisional_overall_cm_pct)
              : null,
          ts: new Date().toISOString(),
          odc: null,
        }
      : null;
  return {
    n,
    state,
    on,
    off,
    bench: 0,
    by: UNAVAIL,
    ts: new Date().toISOString(),
    savedSig: null,
    savedRes,
    odc: costs,
    legacyODC: false,
    gm: savedRes?.cm ?? null,
    gmSource: financial?.status === 'blocked' ? 'api-blocked' : 'api',
  };
}

export function normalizeOpportunityKey(opportunityId: string): string {
  return String(opportunityId).trim().toUpperCase();
}

export function mapOpportunityIndex(opps: ApiOpportunity[]): Map<string, ApiOpportunity> {
  return new Map(opps.map((o) => [normalizeOpportunityKey(o.opportunity_id), o]));
}

function textOrUnavail(value: string | null | undefined): string {
  const t = (value ?? '').trim();
  return t || UNAVAIL;
}

function parseOrderValue(raw: string | null | undefined): number | null {
  if (!raw) return null;
  const cleaned = raw.replace(/[^\d.-]/g, '');
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

function formatCloseDate(raw: string | null | undefined): string | undefined {
  const t = (raw ?? '').trim();
  if (!t) return undefined;
  const d = new Date(t);
  if (Number.isNaN(d.getTime())) return t;
  return d.toISOString().slice(0, 10);
}

function mappingVertical(ctx?: ApiCaseDashboardContext | null): string | null {
  const v = (ctx?.draft_vertical ?? '').trim();
  if (!v || /provisional sandbox/i.test(v)) return null;
  return v;
}

export function opportunityFields(opp: ApiOpportunity | null | undefined, ctx?: ApiCaseDashboardContext | null) {
  const bu = textOrUnavail(opp?.sub_vertical ?? mappingVertical(ctx) ?? null);
  const rateCard = mapSalesforceOpportunityTypeToRateCard(opp?.opportunity_type);
  const oppType =
    rateCard.rateCardType != null
      ? rateCard.rateCardType
      : rateCard.unmapped
        ? UNAVAIL
        : textOrUnavail(opp?.opportunity_type);
  return {
    acc: textOrUnavail(opp?.account_name),
    bu,
    cap: textOrUnavail(opp?.primary_capability),
    model: textOrUnavail(opp?.engagement_model),
    cur: (ctx?.draft_currency_code ?? 'USD').trim() || 'USD',
    stage: textOrUnavail(opp?.stage),
    est: textOrUnavail(ctx?.tech_coe_estimator),
    cp: textOrUnavail(ctx?.client_partner),
    bur: textOrUnavail(ctx?.bu_head),
    src: parseOrderValue(opp?.order_value),
    oppType,
    sourceOpportunityType: rateCard.sourceOpportunityType ?? undefined,
    rateCardUnmapped: rateCard.unmapped || undefined,
    region: opp?.region?.trim() || undefined,
    expectedCloseDate: formatCloseDate(opp?.close_date),
    contractTerm: opp?.project_tenure?.trim() || undefined,
    owner: textOrUnavail(opp?.owner_name),
  };
}

function dashboardVersion(
  row: ApiPricingCase,
  ctx: ApiCaseDashboardContext | null | undefined,
  created: string,
): Version {
  const hasVersion = ctx?.latest_version_number != null;
  const n = hasVersion ? Number(ctx!.latest_version_number) : 1;
  const state = hasVersion
    ? textOrUnavail(ctx?.latest_version_status)
    : row.case_status === 'Approved'
      ? row.case_status
      : 'Working Draft';
  const revRaw = ctx?.provisional_total_revenue;
  const rev =
    revRaw == null || revRaw === ''
      ? null
      : Number(typeof revRaw === 'string' ? revRaw : revRaw);
  const savedRes =
    rev != null && Number.isFinite(rev)
      ? { cost: null, rev, cm: null, ts: ctx?.draft_updated_at ?? created, odc: null }
      : null;
  return {
    n,
    state,
    on: [],
    off: [],
    bench: 0,
    by: UNAVAIL,
    ts: ctx?.draft_updated_at ?? created,
    savedSig: null,
    savedRes,
    odc: odcDefaults(),
  };
}

export function mapDashboardCase(
  row: ApiPricingCase,
  opp?: ApiOpportunity | null,
  ctx?: ApiCaseDashboardContext | null,
): PricingCase {
  const created = row.created_at ?? '';
  const proposal = row.proposal_number ?? opp?.proposal_number ?? null;
  const fields = opportunityFields(opp, ctx);
  const oppTitle = opp?.name?.trim() || `Opportunity ${row.opportunity_id}`;
  const ts = ctx?.draft_updated_at ?? created;
  const displayId = (row.case_display_id ?? '').trim() || undefined;
  return {
    id: row.case_id,
    displayId,
    opp: oppTitle,
    oppId: row.opportunity_id,
    prop: proposal ?? UNAVAIL,
    acc: fields.acc,
    bu: fields.bu,
    cap: fields.cap,
    model: fields.model,
    cur: fields.cur,
    stage: fields.stage,
    est: fields.est,
    cp: fields.cp,
    bur: fields.bur,
    src: fields.src,
    status: row.case_status,
    oppType: fields.oppType !== UNAVAIL ? fields.oppType : undefined,
    sourceOpportunityType: fields.sourceOpportunityType,
    rateCardUnmapped: fields.rateCardUnmapped,
    region: fields.region,
    expectedCloseDate: fields.expectedCloseDate,
    contractTerm: fields.contractTerm,
    owner: fields.owner !== UNAVAIL ? fields.owner : undefined,
    type: undefined,
    vs: [dashboardVersion(row, ctx, created)],
    ev: [
      { ts, who: 'API', type: 'live', txt: 'Loaded from FastAPI' },
      ...(created && created !== ts ? [{ ts: created, who: UNAVAIL, type: 'live', txt: 'Case created' }] : []),
    ],
    quote: null,
    route: null,
  };
}

export function enrichCaseFromWorkspace(
  base: PricingCase,
  input: {
    on: ApiResource[];
    off: ApiResource[];
    costs: ApiAdditionalCost[];
    versions: ApiPricingVersion[];
    financial: ApiFinancialPreview | null;
    opp?: ApiOpportunity | null;
  },
): PricingCase {
  const on = input.on.map(mapResourceRow);
  const off = input.off.map(mapResourceRow);
  const costs = mapAdditionalCosts(input.costs);
  const version = workingDraftVersion(input.versions, on, off, costs, input.financial);
  const fields = opportunityFields(input.opp);
  return {
    ...base,
    opp: input.opp?.name?.trim() || base.opp,
    prop: base.prop !== UNAVAIL ? base.prop : textOrUnavail(input.opp?.proposal_number),
    acc: fields.acc,
    bu: base.bu !== UNAVAIL ? base.bu : fields.bu,
    cap: fields.cap,
    model: fields.model,
    cur: fields.cur,
    stage: fields.stage,
    est: base.est !== UNAVAIL ? base.est : fields.est,
    cp: base.cp !== UNAVAIL ? base.cp : fields.cp,
    bur: base.bur !== UNAVAIL ? base.bur : fields.bur,
    src: fields.src ?? base.src,
    oppType: fields.oppType !== UNAVAIL ? fields.oppType : base.oppType,
    sourceOpportunityType: fields.sourceOpportunityType ?? base.sourceOpportunityType,
    rateCardUnmapped: fields.rateCardUnmapped ?? base.rateCardUnmapped,
    region: fields.region ?? base.region,
    expectedCloseDate: fields.expectedCloseDate ?? base.expectedCloseDate,
    contractTerm: fields.contractTerm ?? base.contractTerm,
    owner: fields.owner !== UNAVAIL ? fields.owner : base.owner,
    status: base.status,
    vs: [version],
    ev: [
      ...base.ev,
      { ts: new Date().toISOString(), who: 'API', type: 'hydrate', txt: 'Draft resources loaded from SQL Server' },
    ],
  };
}

export function emptyLiveDatabase(cases: PricingCase[]) {
  return {
    cases,
    notifs: [],
    costPerm: {},
    policy: { v: 1, cm: 0.5 },
    adminLog: [] as string[],
    importLog: [] as string[],
  };
}