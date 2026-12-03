import { validRegionalPct } from '../domain/renewalCola';
import type { PricingCase, Version } from '../domain/types';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import { numOrNull } from './liveRenewalReviewState';

export function applyRenewalReviewHydration(c: PricingCase, v: Version, api: RenewalReviewApi | null): PricingCase {
  if (!api) return c;
  const snapshotPct = numOrNull(api.version_cola_pct);
  const hasSnap = snapshotPct != null && Number.isFinite(snapshotPct);
  if (api.mandatory_cola) {
    v.mandatoryCola = true;
    const existingPct = v.colaSnapshot?.pct;
    const hasVersionCola = existingPct != null && Number.isFinite(Number(existingPct));
    if (!hasVersionCola) {
      v.colaSnapshot = {
        pct: hasSnap ? snapshotPct : validRegionalPct(snapshotPct) ? snapshotPct : null,
        region: (api.region?.trim() || c.region) ?? undefined,
      };
    }
    const review = api.client_partner_review?.trim();
    v.renewal = {
      ...v.renewal,
      review:
        review === 'Reviewed' || review === 'Pending' || review === 'Not requested'
          ? review
          : v.renewal?.review,
      decision: validRegionalPct(snapshotPct) ? 'applied' : 'pending',
    };
  }
  if (api.contract_end_date) {
    c.contractEndDate = String(api.contract_end_date).slice(0, 10);
  }
  const sow = numOrNull(api.prior_sow_weekly_hours);
  const actual = numOrNull(api.actual_weekly_hours);
  if (sow != null) c.sow = sow;
  if (actual != null) c.actual = actual;
  return c;
}