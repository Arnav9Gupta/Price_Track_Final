import type { WorkCopy } from '../domain/types';
import { createResource, deleteResource, patchResource } from '../services/liveApiAdapter';
import { isPersistedResourceId, rowToCreatePayload, rowToPatchPayload, validateResourceRow } from './liveResourcePayload';

export async function syncResourceWork(caseId: string, work: WorkCopy) {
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
        await createResource(caseId, rowToCreatePayload(row, side));
      } else {
        await patchResource(caseId, row.id, rowToPatchPayload(row, side));
      }
    }
  }

  if (errors.length) {
    throw new Error(errors.join('; '));
  }
}

export async function removePersistedResource(caseId: string, resourceId: string) {
  if (!isPersistedResourceId(resourceId)) return;
  await deleteResource(caseId, resourceId);
}