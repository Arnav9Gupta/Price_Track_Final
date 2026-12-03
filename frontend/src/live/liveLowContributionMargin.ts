/** Overall CM low-margin warning (Live Mode) — informational only; does not block submit. */
import { isRenewal } from '../domain/deckHelpers';
import { totals } from '../domain/calc';
import { totalsWithRenewalCola } from '../domain/renewalCola';
import { parseLiveFinancial } from './liveFinancial';
import type { AppDatabase, PricingCase, Version, WorkCopy } from '../domain/types';

/** Full-precision fraction (0.10 = 10%). */
export const OVERALL_CM_WARNING_THRESHOLD = 0.1;

export const LOW_OVERALL_CM_WARNING =
  'Overall Contribution Margin is at or below 10%. The EVP will be notified if this pricing draft is submitted for approval.';

export function overallCmLowWarning(cm: number | null | undefined): boolean {
  if (cm == null || !Number.isFinite(cm)) return false;
  return cm <= OVERALL_CM_WARNING_THRESHOLD;
}

export function resolveWorkspaceOverallCm(
  c: PricingCase,
  v: Version,
  work: WorkCopy,
  db: AppDatabase | undefined,
): number | null {
  const t = isRenewal(c)
    ? totalsWithRenewalCola(c, v, work, db)
    : totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost, db);
  return t.cm != null && Number.isFinite(t.cm) ? t.cm : null;
}

export function resolveSavedOverallCm(savedFinancial: Record<string, unknown> | null | undefined): number | null {
  const fin = parseLiveFinancial(savedFinancial ?? null);
  if (!fin || fin.provisionalCm == null || !Number.isFinite(fin.provisionalCm)) return null;
  return fin.provisionalCm;
}

export function liveFinancialWarningsForDisplay(
  rawWarnings: string[] | null | undefined,
  cm: number | null,
): string[] {
  const filtered = (rawWarnings ?? []).filter(
    (w) => !/FIN-06.*fixed.overhead/i.test(w) && !/original saved cost/i.test(w),
  );
  if (!overallCmLowWarning(cm)) return filtered;
  if (filtered.some((w) => w.includes(LOW_OVERALL_CM_WARNING.slice(0, 24)))) return filtered;
  return [...filtered, LOW_OVERALL_CM_WARNING];
}