import type { Totals } from '../domain/calc';
import type { ApiFinancialPreview } from './apiTypes';

/** Map immediate client totals to provisional financial-preview fields for parity checks. */
export function clientPreviewFromTotals(t: Totals): Pick<
  ApiFinancialPreview,
  | 'provisional_total_cost'
  | 'provisional_total_revenue'
  | 'provisional_overall_cm_pct'
  | 'provisional_bench_cost'
  | 'provisional_bench_base_cost'
  | 'provisional_chargeable_unused_cost'
> {
  return {
    provisional_total_cost: t.cost != null ? String(t.cost) : null,
    provisional_total_revenue: t.rev != null ? String(t.rev) : null,
    provisional_overall_cm_pct: t.cm != null ? String(t.cm) : null,
    provisional_bench_cost: t.bench != null ? String(t.bench) : null,
    provisional_bench_base_cost: t.benchBase != null ? String(t.benchBase) : null,
    provisional_chargeable_unused_cost: t.chargeableUnused != null ? String(t.chargeableUnused) : null,
  };
}