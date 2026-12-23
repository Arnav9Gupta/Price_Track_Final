import { odcDefaults } from '../domain/odc';
import { extractScenarioStoredHours } from './liveWorkingHours';
import { parseScenarioDisplayNumber } from './liveScenarioNaming';
import { userFacingScenarioBlockers } from './liveScenarioUserMessages';
import { mapAdditionalCosts } from './liveMappers';
import type { OdcRow, ResourceRow, ScenarioEntry, ScenarioResult, WorkCopy } from '../domain/types';
import type {
  ApiAdditionalCost,
  ApiFinancialPreview,
  ApiScenarioHeader,
  ApiScenarioResource,
  ApiScenarioView,
} from './apiTypes';

function billabilityPercent(raw: string | number | null | undefined): string {
  const value = Number(raw);
  if (!Number.isFinite(value)) return '';
  const pct = value > 0 && value <= 1 ? value * 100 : value;
  return String(Math.round(pct));
}

export function mapScenarioResourceLine(row: ApiScenarioResource): ResourceRow {
  const id = row.source_draft_resource_id ?? row.scenario_resource_id ?? row.draft_resource_id;
  return {
    id: String(id),
    cat: row.category_snapshot ?? '',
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
      const hasCost = cost != null && Number.isFinite(cost);
      const hasPrice = price != null && Number.isFinite(price);
      if (!hasCost && !hasPrice) return undefined;
      return {
        ...(hasCost ? { cost } : {}),
        ...(hasPrice ? { price } : {}),
      };
    })(),
    scenarioPinnedRate: true,
  };
}

function numOrNull(raw: unknown): number | null {
  if (raw == null || raw === '') return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}

export function financialToResult(fp: ApiFinancialPreview | null | undefined): ScenarioResult {
  if (!fp) return { cost: null, rev: null, cm: null, gm: null };
  return {
    cost: numOrNull(fp.provisional_total_cost),
    rev:
      numOrNull(fp.provisional_net_revenue) ??
      numOrNull(fp.provisional_total_revenue) ??
      null,
    cm: numOrNull(fp.provisional_overall_cm_pct),
    gm: null,
  };
}

/** Persisted pt.scenario_result totals (authoritative when preview is redacted or recalc-blocked). */
export function storedResultToScenarioResult(stored: Record<string, unknown> | null | undefined): ScenarioResult {
  const row = stored ?? {};
  return {
    cost: numOrNull(row.total_cost),
    rev: numOrNull(row.total_revenue),
    cm: numOrNull(row.cm_pct),
    gm: numOrNull(row.projected_gm_pct),
  };
}

export function resolveScenarioResult(
  view: Pick<ApiScenarioView, 'financial_preview' | 'stored_result'>,
): ScenarioResult {
  const fromPreview = financialToResult(view.financial_preview);
  const fromStored = storedResultToScenarioResult(view.stored_result);
  return {
    cost: fromPreview.cost ?? fromStored.cost,
    rev: fromPreview.rev ?? fromStored.rev,
    cm: fromPreview.cm ?? fromStored.cm,
    gm: fromPreview.gm ?? fromStored.gm,
  };
}

export function scenarioPreviewFromCompareSide(
  side: Record<string, unknown> | null | undefined,
): ApiFinancialPreview | null {
  if (!side || typeof side !== 'object') return null;
  const fp = side.financial_preview;
  return fp && typeof fp === 'object' ? (fp as ApiFinancialPreview) : null;
}

export function formatScenarioMetric(
  entry: ScenarioEntry,
  field: 'cost' | 'rev' | 'cm',
  render: (val: number, field: 'cost' | 'rev' | 'cm') => string,
  opts?: { blockers?: string[] },
): string {
  const val = entry.result[field];
  if (val != null && Number.isFinite(val)) return render(val, field);
  if (entry.stale) return 'Stale snapshot';
  const blockers = userFacingScenarioBlockers(opts?.blockers ?? entry.financialBlockers);
  if (blockers.length) return '—';
  return 'Unavailable';
}

function scenarioCostsToOdc(rows: Array<Record<string, unknown>>): OdcRow[] {
  const costs = rows.map((r) => ({
    cost_type_id: String(r.cost_type_id ?? ''),
    cost_code: '',
    cost_item_name: '',
    fixed_notes: null,
    quantity: r.quantity != null ? String(r.quantity) : null,
    unit_cost: r.unit_cost != null ? String(r.unit_cost) : null,
    months: r.months != null ? String(r.months) : null,
    committed_total_cost: null,
    saved_by: null,
    saved_at: '1',
  })) as ApiAdditionalCost[];
  return mapAdditionalCosts(costs);
}

export function workFromScenarioView(view: ApiScenarioView): WorkCopy {
  const on = view.resources.filter((r) => r.delivery_side === 'Onshore').map(mapScenarioResourceLine);
  const off = view.resources.filter((r) => r.delivery_side === 'Offshore').map(mapScenarioResourceLine);
  const odc = view.additional_costs?.length
    ? scenarioCostsToOdc(view.additional_costs)
    : odcDefaults();
  const capturedHoursPerMonth = extractScenarioStoredHours(view.stored_result);
  return {
    on,
    off,
    bench: 5,
    odc,
    legacyODC: false,
    legacyAdditionalCost: 0,
    capturedHoursPerMonth,
  };
}

export function scenarioViewToEntry(
  view: ApiScenarioView,
  displayId: number,
): ScenarioEntry {
  const work = workFromScenarioView(view);
  return {
    scenarioId: displayId,
    apiScenarioId: view.scenario_id,
    revision: view.revision,
    scenarioName: view.scenario_name,
    stale: view.stale,
    financialBlockers: view.financial_blockers ?? [],
    created: view.created_at,
    inputs: {
      on: work.on,
      off: work.off,
      bench: work.bench,
      odc: work.odc,
      legacyODC: false,
      legacyAdditionalCost: 0,
      discount: 0,
      colaSnapshot: null,
      gm: null,
      gmSource: '',
      hoursPerMonth: extractScenarioStoredHours(view.stored_result),
    },
    result: resolveScenarioResult(view),
  };
}

const UUID_KEY =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function compareSelectorToApi(
  key: string,
  headers: ApiScenarioHeader[],
  _viewsById: Record<string, ApiScenarioView>,
): string | null {
  if (key === 'current') return 'current';
  if (key === 'base') {
    const base = headers.find((h) => h.scenario_kind === 'Base');
    return base ? base.scenario_id : null;
  }
  const saved = headers.filter((h) => h.scenario_kind === 'Saved');
  const normalized = key.trim();
  if (UUID_KEY.test(normalized)) {
    const byUuid = saved.find((h) => h.scenario_id.toLowerCase() === normalized.toLowerCase());
    return byUuid ? byUuid.scenario_id : null;
  }
  const legacyNum = Number(String(normalized).replace(/^s/, ''));
  if (Number.isFinite(legacyNum) && legacyNum > 0) {
    const byName = saved.find((h, i) => parseScenarioDisplayNumber(h.scenario_name, i + 1) === legacyNum);
    if (byName) return byName.scenario_id;
  }
  return null;
}

export function currentDraftScenarioResult(financial: Record<string, unknown> | null | undefined): ScenarioResult {
  const fp = financial as ApiFinancialPreview | null;
  return financialToResult(fp);
}