import { describe, expect, it } from 'vitest';
import type { WorkCopy } from '../domain/types';
import {
  benchAssumptionDirty,
  captureBenchBaseline,
  captureResourceBaseline,
  needsDraftRevisionCapture,
  resourceRowsSig,
} from './liveResourceBaseline';
import { liveWorkspacePending, liveWorkspacePendingExcludingBench } from './liveWorkspaceDomains';

describe('bench-only workspace dirty domains', () => {
  const baseWork: WorkCopy = {
    on: [{ id: 'a', cat: 'X', role: 'R', exp: '3-5 yrs', ppl: '1', mo: '1', bill: '100', covered: 'No', notes: '' }],
    off: [],
    bench: 5,
    odc: [],
  };

  it('treats bench change as assumption dirty, not structural resource dirty', () => {
    const resourceBaseline = captureResourceBaseline(baseWork);
    const benchBaseline = captureBenchBaseline(baseWork);
    const edited = { ...baseWork, bench: 0.5 };
    expect(resourceRowsSig(edited)).toBe(resourceBaseline);
    expect(benchAssumptionDirty(edited, benchBaseline)).toBe(true);
    expect(liveWorkspacePendingExcludingBench(edited, resourceBaseline, null)).toBe(false);
    expect(liveWorkspacePending(edited, resourceBaseline, null, undefined, benchBaseline)).toBe(true);
  });

  it('requires revision capture when bench dirty even if saved_revision equals current_revision', () => {
    const rev = 'a'.repeat(64);
    expect(
      needsDraftRevisionCapture({
        savedRevision: rev,
        currentRevision: rev,
        benchDirty: true,
      }),
    ).toBe(true);
    expect(
      needsDraftRevisionCapture({
        savedRevision: rev,
        currentRevision: rev,
        benchDirty: false,
      }),
    ).toBe(false);
  });
});