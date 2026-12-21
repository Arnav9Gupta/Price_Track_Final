/** Overall CM low-margin warning (Live Mode) — informational only; does not block submit. */
import { isRenewal } from '../domain/deckHelpers';
import { totals } from '../domain/calc';
import { totalsWithRenewalCola } from '../domain/renewalCola';
import { parseLiveFinancial } from './liveFinancial';
import { provisionalCalculationDisplayable } from './liveFinancialAvailability';
import type { AppDatabase, PricingCase, Version, WorkCopy } from '../domain/types';

/** Full-precision fraction (0.10 = 10%). */
export const OVERALL_CM_WARNING_THRESHOLD = 0.1;

export const LOW_OVERALL_CM_WARNING =
  'Overall Contribution Margin is at or below 10%. The EVP will be notified upon successful submission for approval.';

export function normalizeOverallCmFraction(cm: number | null | undefined): number | null {
  if (cm == null || !Number.isFinite(cm)) return null;
  if (cm > 1 && cm <= 100) return cm / 100;
  return cm;
}

export function overallCmLowWarning(cm: number | null | undefined): boolean {
  const normalized = normalizeOverallCmFraction(cm);
  if (normalized == null) return false;
  return normalized <= OVERALL_CM_WARNING_THRESHOLD;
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

/**
 * Live Overall CM for warnings: authoritative backend preview only.
 * Does not fall back to prototype workspace totals in Live mode.
 */
export function resolveLiveOverallCmForWarning(
  _c: PricingCase,
  _v: Version,
  _work: WorkCopy,
  _db: AppDatabase | undefined,
  apiFinancial?: Record<string, unknown> | null,
): number | null {
  const fin = parseLiveFinancial(apiFinancial ?? null);
  if (!fin || !provisionalCalculationDisplayable(fin)) return null;
  const cm = fin.provisionalCm ?? fin.cm;
  if (cm == null) return null;
  return normalizeOverallCmFraction(cm);
}

export function resolveSavedOverallCm(savedFinancial: Record<string, unknown> | null | undefined): number | null {
  const fin = parseLiveFinancial(savedFinancial ?? null);
  if (!fin || fin.provisionalCm == null || !Number.isFinite(fin.provisionalCm)) return null;
  return normalizeOverallCmFraction(fin.provisionalCm);
}

const FIN12_DISPLAY_ROUNDING_WARNING =
  /FIN-12:\s*calculations use full decimal precision;\s*UI may round for display/i;

export function liveFinancialWarningsForDisplay(
  rawWarnings: string[] | null | undefined,
  cm: number | null,
): string[] {
  const filtered = (rawWarnings ?? []).filter(
    (w) =>
      !/FIN-06.*fixed.overhead/i.test(w) &&
      !/original saved cost/i.test(w) &&
      !FIN12_DISPLAY_ROUNDING_WARNING.test(w),
  );
  if (!overallCmLowWarning(cm)) return filtered;
  if (filtered.some((w) => w.includes('Overall Contribution Margin is at or below 10%'))) return filtered;
  return [...filtered, LOW_OVERALL_CM_WARNING];
}