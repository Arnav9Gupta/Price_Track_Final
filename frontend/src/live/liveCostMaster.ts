import { costMasterKey } from '../domain/calc';
import { fetchPricingMaster } from './liveAdminApi';
import type { AppDatabase } from '../domain/types';

export type CostMasterHydration = {
  costMaster: NonNullable<AppDatabase['costMaster']>;
  configured: boolean;
};

/** Hydrate db.costMaster from pt.master_cost_rate (read-only GET). */
export async function fetchCostMasterIntoDb(): Promise<CostMasterHydration> {
  const out: NonNullable<AppDatabase['costMaster']> = {};
  let configured = false;
  for (const side of ['Onshore', 'Offshore'] as const) {
    try {
      const payload = await fetchPricingMaster(side);
      configured = configured || payload.configured === true;
      for (const row of payload.rates ?? []) {
        const cost = row.cost_per_hour != null && row.cost_per_hour !== '' ? Number(row.cost_per_hour) : NaN;
        const price =
          row.price_per_hour != null && row.price_per_hour !== '' ? Number(row.price_per_hour) : NaN;
        if (!Number.isFinite(cost) && !Number.isFinite(price)) continue;
        const key = costMasterKey(side, row.category, row.role, row.experience);
        out[key] = {
          cost: Number.isFinite(cost) ? cost : NaN,
          price: Number.isFinite(price) ? price : undefined,
          by: 'Pricing Master',
          ts: '',
        };
        configured = true;
      }
    } catch {
      /* keep partial / use prototype fallback in calc */
    }
  }
  return { costMaster: out, configured };
}