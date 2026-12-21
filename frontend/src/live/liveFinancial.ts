import type { ApiFinancialPreview } from './apiTypes';
import { liveMoney, livePctFromFraction } from './liveFormatNumbers';

export type LiveFinancialView = {
  status: string;
  /** FIN-05 / input blockers — provisional totals are not authoritative when present. */
  blockers: string[];
  /** FIN-12 / official quote readiness — does not invalidate provisional workspace display. */
  quoteBlockers: string[];
  warnings: string[];
  totalRevenue: number | null;
  totalCost: number | null;
  cm: number | null;
  provisionalRevenue: number | null;
  provisionalCost: number | null;
  provisionalCm: number | null;
  benchCost: number | null;
  benchBaseCost: number | null;
  chargeableUnusedCost: number | null;
  onshoreResourceCost: number | null;
  offshoreResourceCost: number | null;
  savedAdditionalCost: number | null;
  onshoreRevenue: number | null;
  offshoreRevenue: number | null;
  projectedOnshoreGm: number | null;
  projectedOffshoreGm: number | null;
};

function num(v: unknown): number | null {
  if (v == null || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function regionMoney(
  regions: ApiFinancialPreview['provisional_regions'],
  side: string,
  field: 'resource_cost' | 'revenue',
): number | null {
  const bucket = regions?.[side];
  if (!bucket) return null;
  return num(bucket[field]);
}

export function parseLiveFinancial(raw: Record<string, unknown> | null | undefined): LiveFinancialView | null {
  if (!raw) return null;
  const row = raw as ApiFinancialPreview;
  const regions = row.provisional_regions ?? null;
  return {
    status: String(row.status ?? 'unknown'),
    blockers: Array.isArray(row.blockers) ? row.blockers.map(String) : [],
    quoteBlockers: Array.isArray(row.quote_blockers) ? row.quote_blockers.map(String) : [],
    warnings: Array.isArray(row.warnings) ? row.warnings.map(String) : [],
    totalRevenue: num(row.total_revenue),
    totalCost: num(row.total_cost),
    cm: num(row.cm_pct),
    provisionalRevenue: num(row.provisional_total_revenue) ?? num(row.total_revenue),
    provisionalCost: num(row.provisional_total_cost) ?? num(row.total_cost),
    provisionalCm: num(row.provisional_overall_cm_pct) ?? num(row.cm_pct),
    benchCost: num(row.provisional_bench_cost),
    benchBaseCost: num(row.provisional_bench_base_cost),
    chargeableUnusedCost: num(row.provisional_chargeable_unused_cost),
    onshoreResourceCost: regionMoney(regions, 'Onshore', 'resource_cost'),
    offshoreResourceCost: regionMoney(regions, 'Offshore', 'resource_cost'),
    savedAdditionalCost: num(row.saved_additional_cost),
    onshoreRevenue: regionMoney(regions, 'Onshore', 'revenue'),
    offshoreRevenue: regionMoney(regions, 'Offshore', 'revenue'),
    projectedOnshoreGm: num(row.projected_onshore_gm_pct),
    projectedOffshoreGm: num(row.projected_offshore_gm_pct),
  };
}

export function formatLiveMoney(value: number | null) {
  return value == null ? 'Unavailable' : liveMoney(value);
}

export function formatLiveCm(value: number | null) {
  return value == null ? 'Unavailable' : livePctFromFraction(value);
}