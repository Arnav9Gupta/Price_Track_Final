import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { createResource, deleteResource, patchResource } from '../services/liveApiAdapter';
import {
  isPersistedResourceId,
  rowToCreatePayload,
  rowToPatchPayload,
  rowToRateOnlyPatchPayload,
  validateResourceRow,
} from './liveResourcePayload';
import { resolvePersistableRates } from './liveResourceRates';
import { validateLiveWorkMasterCosts } from './liveResourceCostEdit';

/** True when the latest API hydration confirmed both effective rates in SQL. */
export function ratesMarkedPersistedOnServer(row: ResourceRow): boolean {
  return row.serverEffectiveRatesPersisted === true;
}

function rowNeedsPersistedRates(row: ResourceRow, side: 'Onshore' | 'Offshore', db?: AppDatabase): boolean {
  if (!db || !isPersistedResourceId(row.id)) return false;
  const { cost, price } = resolvePersistableRates(row, side, db);
  if (cost == null || price == null) return false;
  if (ratesMarkedPersistedOnServer(row)) {
    const snap = row.rateSnapshot!;
    if (Number(snap.cost) === cost && Number(snap.price) === price) return false;
  }
  return true;
}

export async function syncResourceWork(caseId: string, work: WorkCopy, db?: AppDatabase) {
  const masterBlock = validateLiveWorkMasterCosts(work);
  if (masterBlock) throw new Error(masterBlock);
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
        const created = (await createResource(caseId, rowToCreatePayload(row, side, db, { live: true }))) as {
          draft_resource_id?: string;
        };
        const createdId = created?.draft_resource_id;
        if (typeof createdId === 'string' && isPersistedResourceId(createdId)) {
          row.id = createdId;
        }
      } else {
        await patchResource(caseId, row.id, rowToPatchPayload(row, side, db, { live: true }));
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
      await patchResource(caseId, row.id, rowToRateOnlyPatchPayload(row, side, db, { live: true }));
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