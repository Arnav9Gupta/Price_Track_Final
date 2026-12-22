import { calcRow } from './calc';
import type { AppDatabase, PricingCase, Version, WorkCopy } from './types';
import type { RenewalReviewApi } from '../live/liveRenewalReviewState';
import { isRenewal } from './deckHelpers';
import { liveColaCheckFromReadiness, resolveLiveColaReadiness } from '../live/liveColaReadiness';
import {
  LOW_OVERALL_CM_WARNING,
  overallCmLowWarning,
  resolveLiveOverallCmForWarning,
} from '../live/liveLowContributionMargin';

export type CaseCheck = [ok: boolean, message: string, anchor?: string];

export function runCaseChecks(
  c: PricingCase,
  v: Version,
  work: WorkCopy,
  dirty: boolean,
  db?: AppDatabase,
  liveMode?: boolean,
  renewalReview?: RenewalReviewApi | null | undefined,
  financialAssumptionsDirty?: boolean,
  dbMasterColaPct?: number | null,
): CaseCheck[] {
  const out: CaseCheck[] = [];
  if (!work.on.length && !work.off.length) out.push([false, 'Add resource requirements', 'sec-eff']);
  for (const [side, rows] of [
    ['Onshore', work.on],
    ['Offshore', work.off],
  ] as const) {
    rows.forEach((r, i) => {
      const x = calcRow(side, r, db);
      if (x.err) {
        out.push([
          false,
          `${side} row ${i + 1}: ${x.cost == null || x.rev == null ? 'No effective rates → resolve before submission' : 'Complete valid resource inputs'}`,
          `r-${side}-${i}`,
        ]);
      }
      if (x.coveragePending) {
        out.push([false, `${side} row ${i + 1}: Confirm unused capacity coverage`, `r-${side}-${i}`]);
      }
    });
  }
  if (financialAssumptionsDirty) {
    out.push([false, liveMode ? 'Save bench loading changes first' : 'Save financial assumptions first', 'sec-eff']);
  } else if (dirty) {
    out.push([false, liveMode ? 'Save resource changes first' : 'Save draft first', 'sec-eff']);
  }
  if (isRenewal(c)) {
    const colaReadiness = resolveLiveColaReadiness(c, v, renewalReview, dbMasterColaPct);
    const colaCheck = liveColaCheckFromReadiness(colaReadiness);
    if (colaCheck) {
      out.push([colaCheck[0], colaCheck[1], 'sec-eff']);
    }
  }
  if (!c.bur) out.push([false, 'Assign BU Head', 'sec-rev']);
  if (liveMode) {
    const cm = resolveLiveOverallCmForWarning(c, v, work, db);
    if (overallCmLowWarning(cm)) out.push([true, LOW_OVERALL_CM_WARNING, 'sec-fin']);
  }
  if (!out.length) out.push([true, 'All checks passed', 'sec-eff']);
  else if (out.some((x) => !x[0])) return out.filter((x) => x[1] !== 'All checks passed');
  return out;
}