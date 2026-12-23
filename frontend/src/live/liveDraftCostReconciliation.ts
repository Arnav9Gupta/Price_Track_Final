import type { ResourceRow, WorkCopy } from '../domain/types';

function ratesDiffer(a: number, b: number): boolean {
  return Math.abs(a - b) > 0.000_001;
}

/** Rows that still carry a previously saved manual cost that may differ from Pricing Master on next save. */
export function listPersistedCostMasterDrift(work: WorkCopy): ResourceRow[] {
  const out: ResourceRow[] = [];
  for (const rows of [work.on, work.off]) {
    for (const row of rows) {
      const persisted = row.originalSavedCost;
      const current = row.rateSnapshot?.cost;
      if (persisted == null || !Number.isFinite(persisted)) continue;
      if (current == null || !Number.isFinite(current)) continue;
      if (ratesDiffer(persisted, current)) out.push(row);
    }
  }
  return out;
}

export function draftCostMasterReconciliationNotice(work: WorkCopy): string | null {
  const drift = listPersistedCostMasterDrift(work);
  if (!drift.length) return null;
  const n = drift.length;
  const noun = n === 1 ? 'resource row has' : 'resource rows have';
  return `${n} ${noun} saved costs that differ from the current Pricing Master — Save Draft will persist authoritative master costs and financials may change.`;
}