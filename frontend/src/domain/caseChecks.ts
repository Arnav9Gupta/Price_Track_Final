import { calcRow } from './calc';
import type { AppDatabase, PricingCase, Version, WorkCopy } from './types';
import type { RenewalReviewApi } from '../live/liveRenewalReviewState';
import { numOrNull } from '../live/liveRenewalReviewState';
import { isRenewal } from './deckHelpers';
import { validRegionalPct } from './renewalCola';
import { resolveVersionColaPct } from '../live/liveRenewalReviewState';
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
  renewalReview?: RenewalReviewApi | null,
  financialAssumptionsDirty?: boolean,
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
    const mandatoryCola = v.mandatoryCola || renewalReview?.mandatory_cola === true;
    const snapPct = resolveVersionColaPct(c, v, renewalReview);
    if (mandatoryCola) {
      if (!validRegionalPct(snapPct)) {
        out.push([
          false,
          `Working-draft Regional COLA snapshot missing for ${c.region}; reload the case or save draft to capture the active master`,
          'sec-eff',
        ]);
      }
    } else if (!validRegionalPct(snapPct)) {
      const pendingCp =
        renewalReview?.client_partner_review === 'Pending' ||
        renewalReview?.client_partner_review === 'Not requested';
      if (pendingCp && validRegionalPct(numOrNull(renewalReview?.master_cola_pct))) {
        out.push([false, 'Client Partner COLA review pending', 'sec-eff']);
      } else {
        out.push([false, 'COLA awaits Finance definition', 'sec-eff']);
      }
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