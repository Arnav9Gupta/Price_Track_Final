import type { WorkCopy } from '../domain/types';

/** Keep unsaved bench edits across unrelated hydrates when the working copy was already dirty. */
export function mergeUnsavedBenchAfterHydrate(
  previous: WorkCopy | null | undefined,
  hydrated: WorkCopy,
  preserveUnsaved: boolean,
): WorkCopy {
  if (!preserveUnsaved || !previous) return hydrated;
  return { ...hydrated, bench: previous.bench };
}
