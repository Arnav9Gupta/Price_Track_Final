import type { WorkCopy } from '../domain/types';
import { mapAdditionalCosts, mapResourceRow } from './liveMappers';
import type { ApiAdditionalCost } from './apiTypes';
import { benchApiFractionToUiPercent } from './liveBenchAssumptions';
import { extractVersionSnapshotHours } from './liveWorkingHours';

export type ApiVersionSnapshot = {
  version_number: number;
  version_status: string;
  version_id: string;
  resources?: unknown[];
  additional_costs?: unknown[];
  provisional_result?: { preview_json?: string | Record<string, unknown> | null } | null;
  financial_result?: Record<string, unknown> | null;
  assumptions?: {
    bench_loading_pct?: unknown;
    hours_per_month?: unknown;
    currency_code?: unknown;
    discount_pct?: unknown;
  } | null;
};

function versionResourceToApiRow(row: Record<string, unknown>) {
  return {
    draft_resource_id: row.source_draft_resource_id ?? row.version_resource_id,
    delivery_side: row.delivery_side,
    category_snapshot: row.category_snapshot,
    role_ref: row.role_ref,
    experience_snapshot: row.experience_snapshot,
    location_type: row.location_type,
    people: row.people,
    months: row.months,
    billability_pct: row.billability_pct,
    unused_capacity_covered: row.unused_capacity_covered,
    original_cost_rate: row.original_cost_rate,
    original_price_rate: row.original_price_rate,
    effective_cost_rate: row.effective_cost_rate,
    effective_price_rate: row.effective_price_rate,
    rate_source_ref: row.rate_source_ref,
    rate_currency: row.rate_currency,
    notes: row.notes,
  };
}

export function mapVersionSnapshotToWork(snapshot: ApiVersionSnapshot): WorkCopy {
  const resources = (snapshot.resources ?? []) as Record<string, unknown>[];
  const on = resources
    .filter((r) => String(r.delivery_side) === 'Onshore')
    .map((r) => mapResourceRow(versionResourceToApiRow(r) as import('./apiTypes').ApiResource));
  const off = resources
    .filter((r) => String(r.delivery_side) === 'Offshore')
    .map((r) => mapResourceRow(versionResourceToApiRow(r) as import('./apiTypes').ApiResource));
  const costRows = Array.isArray(snapshot.additional_costs)
    ? (snapshot.additional_costs as Record<string, unknown>[]).map((row) => ({
        cost_type_id: String(row.cost_type_id ?? ''),
        cost_code: String(row.cost_code ?? ''),
        cost_item_name: String(row.cost_item_name ?? row.cost_item_name_snapshot ?? ''),
        fixed_notes: (row.fixed_notes ?? row.fixed_notes_snapshot ?? null) as string | null,
        quantity: row.quantity as string | null,
        unit_cost: row.unit_cost as string | null,
        months: row.months as string | null,
        committed_total_cost: (row.total_cost ?? row.committed_total_cost ?? null) as string | null,
      }))
    : [];
  const odc = mapAdditionalCosts(costRows as ApiAdditionalCost[]);
  const capturedBench =
    snapshot.assumptions?.bench_loading_pct ??
    (snapshot.financial_result as { bench_loading_pct?: unknown } | null)?.bench_loading_pct ??
    (typeof snapshot.provisional_result?.preview_json === 'object'
      ? (snapshot.provisional_result.preview_json as { bench_loading_pct?: unknown } | null)?.bench_loading_pct
      : undefined);
  return {
    on,
    off,
    bench: benchApiFractionToUiPercent(capturedBench),
    odc,
    legacyODC: false,
    legacyAdditionalCost: 0,
    capturedHoursPerMonth: extractVersionSnapshotHours(snapshot),
  };
}

export function mapVersionSnapshotFinancial(snapshot: ApiVersionSnapshot): Record<string, unknown> | null {
  const prov = snapshot.provisional_result?.preview_json;
  if (prov != null) {
    if (typeof prov === 'string') {
      try {
        return JSON.parse(prov) as Record<string, unknown>;
      } catch {
        return null;
      }
    }
    return prov as Record<string, unknown>;
  }
  const fin = snapshot.financial_result;
  if (!fin) return null;
  return {
    provisional_total_cost: fin.total_cost != null ? String(fin.total_cost) : null,
    provisional_total_revenue: fin.total_revenue != null ? String(fin.total_revenue) : null,
    saved_additional_cost: fin.additional_cost != null ? String(fin.additional_cost) : null,
  };
}