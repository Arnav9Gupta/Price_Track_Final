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

function mapResourceRow(row: ApiResource): ResourceRow {
  const billPct = Number(row.billability_pct);
  return {
    id: row.draft_resource_id,
    cat: row.delivery_side,
    role: row.role_ref,
    exp: row.experience_snapshot ?? '',
    ppl: row.people,
    mo: row.months,
    bill: Number.isFinite(billPct) ? String(Math.round(billPct * 100)) : '',
    notes: row.notes ?? '',
    covered: row.unused_capacity_covered ? 'Yes' : 'No',
    location: row.location_type ?? '',
    source: row.rate_source_ref ?? undefined,
    rateSnapshot:
      row.effective_cost_rate != null || row.effective_price_rate != null
        ? {
            cost: Number(row.effective_cost_rate ?? row.original_cost_rate ?? 0),
            price: Number(row.effective_price_rate ?? row.original_price_rate ?? 0),
          }
        : undefined,
  };
}

const PT5B_ODC_ORDER = ['PT5B_1', 'PT5B_2', 'PT5B_3', 'PT5B_4'] as const;

function mapAdditionalCosts(rows: ApiAdditionalCost[]): OdcRow[] {
  const defaults = odcDefaults();
  const byCode = new Map(rows.map((r) => [r.cost_code, r]));
  return defaults.map((d, index) => {
    const row = byCode.get(PT5B_ODC_ORDER[index] ?? '') ?? byCode.get(d.category ?? '');
    if (!row) return { ...d };
    return {
      ...d,
      item: row.cost_item_name ?? d.item,
      category: row.cost_code,
      quantity: row.quantity ?? '',
      unitCost: row.unit_cost ?? '',
      months: row.months ?? '',
      notes: row.fixed_notes ?? d.notes,
    };
  });
}

function versionFromApi(
  versions: ApiPricingVersion[],
  on: ResourceRow[],
  off: ResourceRow[],
  costs: OdcRow[],
  financial: ApiFinancialPreview | null,
): Version {
  const latest = versions[0];
  const n = latest?.version_number ?? 1;
  const state = latest?.version_status ?? 'Draft';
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
  return new Map(opps.map((o) => [o.opportunity_id, o]));
}

export function mapDashboardCase(row: ApiPricingCase, opp?: ApiOpportunity | null): PricingCase {
  const created = row.created_at ?? '';
  return {
    id: row.case_id,
    opp: opp?.name?.trim() || row.opportunity_id,
    oppId: row.opportunity_id,
    prop: row.proposal_number ?? UNAVAIL,
    acc: UNAVAIL,
    bu: UNAVAIL,
    cap: UNAVAIL,
    model: UNAVAIL,
    cur: UNAVAIL,
    stage: opp?.stage ?? UNAVAIL,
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
  const version = versionFromApi(input.versions, on, off, costs, input.financial);
  return {
    ...base,
    opp: input.opp?.name?.trim() || base.opp,
    stage: input.opp?.stage ?? base.stage,
    status: base.status,
    vs: [version, ...base.vs.filter((v) => v.n !== version.n)],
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