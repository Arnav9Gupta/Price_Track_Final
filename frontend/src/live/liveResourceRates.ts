import { resolveReferenceCost, resolveReferencePrice } from '../domain/calc';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { normalizeLiveExperience } from './liveResourceOptions';

export function resourceRowLabel(row: ResourceRow, side: 'Onshore' | 'Offshore'): string {
  const cat = row.cat.trim() || '—';
  const role = (row.role || row.roleLabel || '').trim() || '—';
  const exp = normalizeLiveExperience(row.exp) || '—';
  return `${side} — ${cat} ${role} (${exp})`;
}

/** Rates eligible for API persistence (snapshot, manual entry, or authorized pricing master). */
export function resolvePersistableRates(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db: AppDatabase,
): { cost: number | null; price: number | null; fromMaster: boolean } {
  const role = (row.role || row.roleLabel || '').trim();
  const snapCost = row.rateSnapshot?.cost;
  const snapPrice = row.rateSnapshot?.price;
  const manualCost = row.demoRateInputs?.cost;
  const manualPrice = row.demoRateInputs?.price;

  let cost: number | null =
    manualCost != null && Number.isFinite(Number(manualCost))
      ? Number(manualCost)
      : snapCost != null && Number.isFinite(Number(snapCost))
        ? Number(snapCost)
        : null;
  let price: number | null =
    manualPrice != null && Number.isFinite(Number(manualPrice))
      ? Number(manualPrice)
      : snapPrice != null && Number.isFinite(Number(snapPrice))
        ? Number(snapPrice)
        : null;

  if (cost != null && price != null) {
    return { cost, price, fromMaster: false };
  }

  if (!row.cat.trim() || !role || !normalizeLiveExperience(row.exp)) {
    return { cost, price, fromMaster: false };
  }

  const refCost = resolveReferenceCost(side, row.cat, role, row.exp, db);
  const refPrice = resolveReferencePrice(side, row.cat, role, row.exp, db);
  if (refCost != null && refPrice != null) {
    return { cost: refCost.refCostPerHour, price: refPrice, fromMaster: true };
  }

  return { cost, price, fromMaster: false };
}

export function validateResourceRates(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db: AppDatabase,
): string | null {
  const { cost, price } = resolvePersistableRates(row, side, db);
  if (cost == null || price == null) {
    return `${resourceRowLabel(row, side)}: Cost $/hr and Price $/hr are required.`;
  }
  if (cost < 0 || price < 0) {
    return `${resourceRowLabel(row, side)}: Rates must be zero or greater.`;
  }
  return null;
}