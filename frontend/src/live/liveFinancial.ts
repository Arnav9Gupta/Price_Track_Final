import type { ApiFinancialPreview } from './apiTypes';
import { money, pc } from '../domain/format';

export type LiveFinancialView = {
  status: string;
  blockers: string[];
  warnings: string[];
  totalRevenue: number | null;
  totalCost: number | null;
  cm: number | null;
  provisionalRevenue: number | null;
  provisionalCost: number | null;
  provisionalCm: number | null;
  benchCost: number | null;
};

function num(v: unknown): number | null {
  if (v == null || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function parseLiveFinancial(raw: Record<string, unknown> | null | undefined): LiveFinancialView | null {
  if (!raw) return null;
  const row = raw as ApiFinancialPreview;
  return {
    status: String(row.status ?? 'unknown'),
    blockers: Array.isArray(row.blockers) ? row.blockers.map(String) : [],
    warnings: Array.isArray(row.warnings) ? row.warnings.map(String) : [],
    totalRevenue: num(row.total_revenue),
    totalCost: num(row.total_cost),
    cm: num(row.cm_pct),
    provisionalRevenue: num(row.provisional_total_revenue),
    provisionalCost: num(row.provisional_total_cost),
    provisionalCm: num(row.provisional_overall_cm_pct),
    benchCost: num(row.provisional_bench_cost),
  };
}

export function formatLiveMoney(value: number | null) {
  return value == null ? 'Unavailable' : money(value);
}

export function formatLiveCm(value: number | null) {
  return value == null ? 'Unavailable' : pc(value);
}