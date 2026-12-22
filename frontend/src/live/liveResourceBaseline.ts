import type { WorkCopy } from '../domain/types';

/** Signature of persisted onshore/offshore rows only — excludes bench and Additional Costs. */
export function resourceRowsSig(work: Pick<WorkCopy, 'on' | 'off'>): string {
  return JSON.stringify([work.on, work.off]);
}

/** Legacy combined sig (on/off/bench) — parse only for migration from older session baselines. */
export function resourceWorkSig(work: Pick<WorkCopy, 'on' | 'off' | 'bench'>): string {
  return JSON.stringify([work.on, work.off, work.bench]);
}

export function benchAssumptionSig(bench: number | string): string {
  return JSON.stringify(Number(bench));
}

export function resourcesDirty(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  if (!work) return false;
  if (persistedResourceSig == null) return false;
  const rowsSig = resourceRowsSig(work);
  if (persistedResourceSig === rowsSig) return false;
  try {
    const parsed = JSON.parse(persistedResourceSig) as unknown;
    if (Array.isArray(parsed)) {
      if (parsed.length >= 3) {
        return rowsSig !== JSON.stringify([parsed[0], parsed[1]]);
      }
      if (parsed.length === 2) {
        return rowsSig !== JSON.stringify(parsed);
      }
    }
  } catch {
  }
  return resourceWorkSig(work) !== persistedResourceSig;
}

export function benchAssumptionDirty(
  work: WorkCopy | null | undefined,
  persistedBenchSig: string | null | undefined,
): boolean {
  if (!work) return false;
  if (persistedBenchSig == null) return false;
  return benchAssumptionSig(work.bench) !== persistedBenchSig;
}

/** Resource-row dirty check that ignores bench loading (persisted on Save Draft). */
export function resourcesDirtyExcludingBench(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  return resourcesDirty(work, persistedResourceSig);
}

/** True when Live work is mounted but resource baseline was not established after hydration. */
export function resourceBaselineUnset(
  work: WorkCopy | null | undefined,
  persistedResourceSig: string | null | undefined,
): boolean {
  return !!work && persistedResourceSig == null;
}

export function captureResourceBaseline(work: WorkCopy): string {
  return resourceRowsSig(work);
}

export function captureBenchBaseline(work: WorkCopy): string {
  return benchAssumptionSig(work.bench);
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

export function needsDraftRevisionCapture(args: {
  savedRevision: string | null | undefined;
  currentRevision: string | null | undefined;
  benchDirty: boolean;
}): boolean {
  const { savedRevision, currentRevision, benchDirty } = args;
  if (!currentRevision) return false;
  if (benchDirty) return true;
  if (savedRevision == null || savedRevision === '') return true;
  return savedRevision !== currentRevision;
}