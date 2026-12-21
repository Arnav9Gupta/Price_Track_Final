import { additionalCostsPending } from '../domain/odc';
import type { AppDatabase, OdcRow, WorkCopy } from '../domain/types';
import { resourcesDirty, resourcesDirtyExcludingBench } from './liveResourceBaseline';
import { workHasResolvableUnpersistedRates } from './liveResourceSync';

export function liveResourcesDirty(
  work: WorkCopy | null,
  persistedResourceSig: string | null,
): boolean {
  return resourcesDirty(work, persistedResourceSig);
}

export function liveAdditionalCostsDirty(work: WorkCopy | null, additionalDraft: OdcRow[] | null): boolean {
  if (!work) return false;
  const staged = additionalDraft ?? work.odc;
  return additionalCostsPending(work.odc, staged);
}

export function liveRatesPersistencePending(work: WorkCopy | null, db?: AppDatabase): boolean {
  if (!work || !db) return false;
  return workHasResolvableUnpersistedRates(work, db);
}

export function liveWorkspacePending(
  work: WorkCopy | null,
  persistedResourceSig: string | null,
  additionalDraft: OdcRow[] | null,
  db?: AppDatabase,
): boolean {
  return (
    liveResourcesDirty(work, persistedResourceSig) ||
    liveAdditionalCostsDirty(work, additionalDraft) ||
    liveRatesPersistencePending(work, db)
  );
}

/** Gate before revision capture — bench loading is persisted on Save Draft itself. */
export function liveWorkspacePendingExcludingBench(
  work: WorkCopy | null,
  persistedResourceSig: string | null,
  additionalDraft: OdcRow[] | null,
  db?: AppDatabase,
): boolean {
  return (
    resourcesDirtyExcludingBench(work, persistedResourceSig) ||
    liveAdditionalCostsDirty(work, additionalDraft) ||
    liveRatesPersistencePending(work, db)
  );
}