import { isRenewal } from './deckHelpers';
import type { AppDatabase, PricingCase } from './types';

/** Shift ISO date (YYYY-MM-DD) by months (prototype calendarShift). */
export function calendarShift(isoDate: string, monthDelta: number): string {
  const d = new Date(isoDate + 'T12:00:00Z');
  const day = d.getUTCDate();
  d.setUTCDate(1);
  d.setUTCMonth(d.getUTCMonth() + monthDelta);
  const end = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
  d.setUTCDate(Math.min(day, end));
  return d.toISOString().slice(0, 10);
}

export function previewLocalDay(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}

/** Assign synthetic contract end dates and alert bookkeeping (prototype enrichRenewals). */
export function enrichRenewalCaseMetadata(db: AppDatabase): void {
  let index = 0;
  for (const c of db.cases) {
    if (!isRenewal(c)) continue;
    if (!c.contractEndDate) {
      c.contractEndDate = calendarShift(previewLocalDay(), [4, 3, 8, 1][index++ % 4]);
    }
    c.renewalAlertKeys = c.renewalAlertKeys ?? [];
    c.utilizationAlerts = c.utilizationAlerts ?? [];
    for (const v of c.vs) {
      v.renewal ??= {
        decision: v.state === 'Draft' ? 'pending' : 'applied',
        appliedPct: v.state === 'Draft' ? 0 : v.colaSnapshot?.pct ?? 0,
        review: v.state === 'Draft' ? 'Not requested' : 'Reviewed',
      };
    }
  }
}

export type PushNotificationFn = (
  db: AppDatabase,
  to: string,
  txt: string,
  caseId: string,
  anchor: string,
) => void;

/** Prototype evaluateRenewalAlerts — in-app notifications only. Returns true if any notification was added. */
export function evaluateRenewalAlerts(db: AppDatabase, push: PushNotificationFn, today = previewLocalDay()): boolean {
  let changed = false;
  for (const c of db.cases) {
    if (!isRenewal(c)) continue;
    const end = c.contractEndDate;
    if (end && today <= end) {
      const in3 = today >= calendarShift(end, -3);
      const in4 = today >= calendarShift(end, -4);
      const lead = in3 ? 3 : in4 ? 4 : null;
      if (lead) {
        for (const person of new Set([c.est, c.cp, c.bur, 'EVP', 'CEO'].filter(Boolean))) {
          const key = [end, lead, person].join('|');
          if (!c.renewalAlertKeys!.includes(key)) {
            push(
              db,
              person,
              `${c.id}: renewal ends ${end}; ${lead}-month advance alert. Review regional COLA and utilization.`,
              c.id,
              'sec-eff',
            );
            c.renewalAlertKeys!.push(key);
            changed = true;
          }
        }
      }
    }
    const gap = Number(c.actual) - Number(c.sow);
    const utilKey = [c.actual, c.sow, c.contractEndDate].join('|');
    if (gap > 0 && !c.utilizationAlerts!.includes(utilKey)) {
      push(
        db,
        c.est,
        `${c.id}: actual utilization exceeds SOW by ${gap} h/week (${gap / 40} additional resource equivalent). Review additional resources.`,
        c.id,
        'sec-eff',
      );
      c.utilizationAlerts!.push(utilKey);
      changed = true;
    }
  }
  return changed;
}
