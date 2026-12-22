import { validRegionalPct } from '../domain/renewalCola';
import type { PricingCase, Version } from '../domain/types';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import { numOrNull } from './liveRenewalReviewState';

export function applyRenewalReviewHydration(c: PricingCase, v: Version, api: RenewalReviewApi | null): PricingCase {
  if (!api) return c;
  const snapshotPct = numOrNull(api.version_cola_pct);
  const hasSnap = snapshotPct != null && Number.isFinite(snapshotPct);
  const region = (api.region?.trim() || c.region) ?? undefined;
  let nextV: Version = { ...v };
  if (api.mandatory_cola) {
    nextV = { ...nextV, mandatoryCola: true };
    if (hasSnap && validRegionalPct(snapshotPct)) {
      nextV = { ...nextV, colaSnapshot: { pct: snapshotPct, region } };
    } else if (!validRegionalPct(nextV.colaSnapshot?.pct)) {
      nextV = { ...nextV, colaSnapshot: { pct: hasSnap ? snapshotPct : null, region } };
    }
    const review = api.client_partner_review?.trim();
    nextV = {
      ...nextV,
      renewal: {
        ...nextV.renewal,
        review:
          review === 'Reviewed' || review === 'Pending' || review === 'Not requested'
            ? review
            : nextV.renewal?.review,
        decision: validRegionalPct(snapshotPct) ? 'applied' : 'pending',
      },
    };
  }
  let nextCase: PricingCase = {
    ...c,
    vs: c.vs.map((row) => (row.n === nextV.n ? nextV : row)),
  };
  if (api.contract_end_date) {
    nextCase = { ...nextCase, contractEndDate: String(api.contract_end_date).slice(0, 10) };
  }
  const sow = numOrNull(api.prior_sow_weekly_hours);
  const actual = numOrNull(api.actual_weekly_hours);
  if (sow != null) nextCase = { ...nextCase, sow };
  if (actual != null) nextCase = { ...nextCase, actual };
  return nextCase;
}