import { resolveEffectiveResourceRates } from '../domain/calc';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { normalizeLiveExperience } from './liveResourceOptions';

export function resourceRowLabel(row: ResourceRow, side: 'Onshore' | 'Offshore'): string {
  const cat = row.cat.trim() || '—';
  const role = (row.role || row.roleLabel || '').trim() || '—';
  const exp = normalizeLiveExperience(row.exp) || '—';
  return `${side} — ${cat} ${role} (${exp})`;
}

/** Same effective rates as ResourceTable / calcRow (master, snapshot, manual, approved fallbacks). */
export function resolvePersistableRates(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db: AppDatabase,
): { cost: number | null; price: number | null; fromMaster: boolean } {
  return resolveEffectiveResourceRates(side, row, db);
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