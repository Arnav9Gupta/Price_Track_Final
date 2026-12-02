import type { WorkCopy } from '../domain/types';

/** Signature of persisted onshore/offshore/bench only — excludes Additional Costs. */
export function resourceWorkSig(work: Pick<WorkCopy, 'on' | 'off' | 'bench'>): string {
  return JSON.stringify([work.on, work.off, work.bench]);
}

export function resourcesDirty(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  if (!work || persistedResourceSig == null) return false;
  return resourceWorkSig(work) !== persistedResourceSig;
}

export function captureResourceBaseline(work: WorkCopy): string {
  return resourceWorkSig(work);
}