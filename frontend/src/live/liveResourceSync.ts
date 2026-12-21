import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { createResource, deleteResource, patchResource } from '../services/liveApiAdapter';
import { isPersistedResourceId, rowToCreatePayload, rowToPatchPayload, validateResourceRow } from './liveResourcePayload';
import { resolvePersistableRates } from './liveResourceRates';

function rowNeedsPersistedRates(row: ResourceRow, side: 'Onshore' | 'Offshore', db?: AppDatabase): boolean {
  if (!db || !isPersistedResourceId(row.id)) return false;
  const snap = row.rateSnapshot;
  const hasSnap =
    snap?.cost != null &&
    snap?.price != null &&
    Number.isFinite(Number(snap.cost)) &&
    Number.isFinite(Number(snap.price));
  if (hasSnap) return false;
  const { cost, price } = resolvePersistableRates(row, side, db);
  return cost != null && price != null;
}

export async function syncResourceWork(caseId: string, work: WorkCopy, db?: AppDatabase) {
  const errors: string[] = [];

  for (const side of ['Onshore', 'Offshore'] as const) {
    const rows = side === 'Onshore' ? work.on : work.off;
    for (const row of rows) {
      const rowError = validateResourceRow(row, side);
      if (rowError) {
        errors.push(`${side}: ${rowError}`);
        continue;
      }
      if (!isPersistedResourceId(row.id)) {
        await createResource(caseId, rowToCreatePayload(row, side, db));
      } else {
        await patchResource(caseId, row.id, rowToPatchPayload(row, side, db));
      }
    }
  }

  if (errors.length) {
    throw new Error(errors.join('; '));
  }
}

/** Persist master- or snapshot-resolved effective rates when the row is otherwise unchanged. */
export async function persistResolvableResourceRates(caseId: string, work: WorkCopy, db: AppDatabase) {
  for (const side of ['Onshore', 'Offshore'] as const) {
    const rows = side === 'Onshore' ? work.on : work.off;
    for (const row of rows) {
      if (!rowNeedsPersistedRates(row, side, db)) continue;
      const rowError = validateResourceRow(row, side);
      if (rowError) continue;
      await patchResource(caseId, row.id, rowToPatchPayload(row, side, db));
    }
  }
}

export function workHasResolvableUnpersistedRates(work: WorkCopy, db: AppDatabase): boolean {
  for (const side of ['Onshore', 'Offshore'] as const) {
    const rows = side === 'Onshore' ? work.on : work.off;
    if (rows.some((row) => rowNeedsPersistedRates(row, side, db))) return true;
  }
  return false;
}

export async function removePersistedResource(caseId: string, resourceId: string) {
  if (!isPersistedResourceId(resourceId)) return;
  await deleteResource(caseId, resourceId);
}