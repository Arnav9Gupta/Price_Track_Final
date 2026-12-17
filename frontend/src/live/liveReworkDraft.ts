import type { PricingCase } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';

export function isReworkCreateRevisionBlock(reason: string | null | undefined): boolean {
  const text = (reason ?? '').trim().toLowerCase();
  return text.includes('revised draft') || text.includes('create editable draft');
}

export function latestReturnedVersionNumber(c: PricingCase): number | null {
  let best: number | null = null;
  for (const v of c.vs) {
    if (v.state !== 'Returned') continue;
    if (best == null || v.n > best) best = v.n;
  }
  return best;
}

export function needsExplicitReworkRevision(
  bundle: LiveCaseBundle | null | undefined,
  c: PricingCase,
): { required: true; sourceVersion: number } | { required: false } {
  if (bundle?.draftStatus !== 'Locked') return { required: false };
  if (bundle.reopenPermitted) return { required: false };
  const reason = bundle.reopenBlockReason ?? '';
  if (!isReworkCreateRevisionBlock(reason)) return { required: false };
  const source = latestReturnedVersionNumber(c);
  if (source == null) return { required: false };
  return { required: true, sourceVersion: source };
}

export function logicalWorkingDraftVersion(c: PricingCase): number | null {
  const working = c.vs[c.vs.length - 1];
  if (!working) return null;
  if (working.state === 'Draft' || working.state === 'Working Draft') return working.n;
  return null;
}