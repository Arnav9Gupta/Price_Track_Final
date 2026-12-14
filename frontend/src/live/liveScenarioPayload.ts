import { billabilityFraction } from './liveResourcePayload';
import { isPersistedResourceId } from './liveResourcePayload';
import type { ResourceRow, WorkCopy } from '../domain/types';

export function buildResourceOverrides(
  committed: WorkCopy,
  staging: WorkCopy,
): Record<string, Record<string, unknown>> {
  const overrides: Record<string, Record<string, unknown>> = {};
  const sides: Array<['Onshore' | 'Offshore', ResourceRow[]]> = [
    ['Onshore', staging.on],
    ['Offshore', staging.off],
  ];
  for (const [side, rows] of sides) {
    const byId = new Map(committed[side === 'Onshore' ? 'on' : 'off'].map((r) => [r.id, r]));
    for (const row of rows) {
      if (!isPersistedResourceId(row.id)) continue;
      const base = byId.get(row.id);
      if (!base) continue;
      const patch: Record<string, unknown> = {};
      const bill = billabilityFraction(row);
      const baseBill = billabilityFraction(base);
      if ((row.role || '').trim() !== (base.role || '').trim()) patch.role_ref = (row.role || '').trim();
      if ((row.exp || '') !== (base.exp || '')) patch.experience_snapshot = row.exp?.trim() || null;
      if (String(row.ppl) !== String(base.ppl)) patch.people = String(Number(row.ppl));
      if (String(row.mo) !== String(base.mo)) patch.months = String(Number(row.mo));
      if (bill != null && baseBill != null && bill !== baseBill) patch.billability_pct = String(bill);
      const covered = row.covered === 'Yes' || bill === 1;
      const baseCovered = base.covered === 'Yes' || baseBill === 1;
      if (covered !== baseCovered) patch.unused_capacity_covered = covered;
      const cost = row.rateSnapshot?.cost ?? row.demoRateInputs?.cost;
      const baseCost = base.rateSnapshot?.cost ?? base.demoRateInputs?.cost;
      if (cost != null && baseCost != null && Number(cost) !== Number(baseCost)) {
        patch.effective_cost_rate = String(cost);
      } else if (cost != null && baseCost == null && Number.isFinite(Number(cost))) {
        patch.effective_cost_rate = String(cost);
      }
      const price = row.rateSnapshot?.price ?? row.demoRateInputs?.price;
      const basePrice = base.rateSnapshot?.price ?? base.demoRateInputs?.price;
      if (price != null && basePrice != null && Number(price) !== Number(basePrice)) {
        patch.effective_price_rate = String(price);
      } else if (price != null && basePrice == null && Number.isFinite(Number(price))) {
        patch.effective_price_rate = String(price);
      }
      if (patch.effective_cost_rate !== undefined || patch.effective_price_rate !== undefined) {
        const storedCurrency = row.rateCurrency?.trim().toUpperCase();
        patch.rate_currency = storedCurrency && storedCurrency.length === 3 ? storedCurrency : 'USD';
      }
      if ((row.notes || '') !== (base.notes || '')) patch.notes = row.notes?.trim() || null;
      if ((row.location || '') !== (base.location || '')) patch.location_type = row.location?.trim() || null;
      if (Object.keys(patch).length) {
        if (!patch.delivery_side) patch.delivery_side = side;
        overrides[row.id] = patch;
      }
    }
  }
  return overrides;
}

export function stagingOverrideCount(committed: WorkCopy, staging: WorkCopy): number {
  return Object.keys(buildResourceOverrides(committed, staging)).length;
}

export function overridesToCreateBody(
  scenarioName: string,
  overrides: Record<string, Record<string, unknown>>,
) {
  return {
    scenario_name: scenarioName,
    resource_overrides: overrides,
  };
}