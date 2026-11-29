import { odcDefaults } from '../domain/odc';
import type { OdcRow, PricingCase, ResourceRow, Version } from '../domain/types';
import type {
  ApiAdditionalCost,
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

function mapResourceRow(row: ApiResource): ResourceRow {
  return {
    id: String(row.draft_resource_id),
    cat: '',
    role: row.role_ref,
    roleLabel: row.role_ref,
    exp: row.experience_snapshot ?? '',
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
      if (cost == null || price == null || !Number.isFinite(cost) || !Number.isFinite(price)) return undefined;
      return { cost, price };
    })(),
  };
}

const PT5B_ODC_ORDER = ['PT5B_1', 'PT5B_2', 'PT5B_3', 'PT5B_4'] as const;

export function mapAdditionalCosts(rows: ApiAdditionalCost[]): OdcRow[] {
  const defaults = odcDefaults();
  const byCode = new Map(rows.map((r) => [r.cost_code, r]));
  return defaults.map((d, index) => {
    const row = byCode.get(PT5B_ODC_ORDER[index] ?? '') ?? byCode.get(d.category ?? '');
    if (!row) return { ...d };
    return {
      ...d,
      item: row.cost_item_name ?? d.item,
      category: row.cost_code,
      costTypeId: row.cost_type_id,
      quantity: row.quantity ?? '',
      unitCost: row.unit_cost ?? '',
      months: row.months ?? '',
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

export function mapOpportunityIndex(opps: ApiOpportunity[]): Map<string, ApiOpportunity> {
  return new Map(opps.map((o) => [String(o.opportunity_id).trim(), o]));
}

export function mapDashboardCase(row: ApiPricingCase, opp?: ApiOpportunity | null): PricingCase {
  const created = row.created_at ?? '';
  const proposal = row.proposal_number ?? opp?.proposal_number ?? null;
  return {
    id: row.case_id,
    opp: opp?.name?.trim() || `Opportunity ${row.opportunity_id}`,
    oppId: row.opportunity_id,
    prop: proposal ?? UNAVAIL,
    acc: UNAVAIL,
    bu: UNAVAIL,
    cap: UNAVAIL,
    model: UNAVAIL,
    cur: 'USD',
    stage: opp?.stage?.trim() || UNAVAIL,
    est: UNAVAIL,
    cp: UNAVAIL,
    bur: UNAVAIL,
    src: null,
    status: row.case_status,
    type: undefined,
    vs: [
      {
        n: 1,
        state: row.case_status,
        on: [],
        off: [],
        bench: 0,
        by: UNAVAIL,
        ts: created,
        savedSig: null,
        savedRes: null,
        odc: odcDefaults(),
      },
    ],
    ev: [{ ts: created, who: UNAVAIL, type: 'live', txt: 'Loaded from FastAPI' }],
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
  return {
    ...base,
    opp: input.opp?.name?.trim() || base.opp,
    stage: input.opp?.stage ?? base.stage,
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