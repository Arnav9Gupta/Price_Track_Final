import type { WorkCopy } from '../domain/types';

/** Signature of persisted onshore/offshore/bench only — excludes Additional Costs. */
export function resourceWorkSig(work: Pick<WorkCopy, 'on' | 'off' | 'bench'>): string {
  return JSON.stringify([work.on, work.off, work.bench]);
}

export function resourcesDirty(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  if (!work) return false;
  if (persistedResourceSig == null) return false;
  return resourceWorkSig(work) !== persistedResourceSig;
}

/** Resource-row dirty check that ignores bench loading (persisted on Save Draft). */
export function resourcesDirtyExcludingBench(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  if (!work || persistedResourceSig == null) return false;
  try {
    const parsed = JSON.parse(persistedResourceSig) as unknown;
    if (!Array.isArray(parsed) || parsed.length < 2) {
      return resourcesDirty(work, persistedResourceSig);
    }
    return JSON.stringify([work.on, work.off]) !== JSON.stringify([parsed[0], parsed[1]]);
  } catch {
    return resourcesDirty(work, persistedResourceSig);
  }
}

/** True when Live work is mounted but resource baseline was not established after hydration. */
export function resourceBaselineUnset(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  return !!work && persistedResourceSig == null;
}

export function captureResourceBaseline(work: WorkCopy): string {
  return resourceWorkSig(work);
}

export function preserveResourceBaselineOnOdcMerge(
  prevWork: WorkCopy,
  prevBaseline: string | null,
  nextOdc: WorkCopy['odc'],
): { work: WorkCopy; persistedResourceSig: string | null; dirty: boolean } {
  const work: WorkCopy = {
    ...prevWork,
    on: prevWork.on,
    off: prevWork.off,
    odc: nextOdc,
  };
  const baseline = prevBaseline;
  const dirty = resourcesDirty(work, baseline);
  return { work, persistedResourceSig: baseline, dirty };
}