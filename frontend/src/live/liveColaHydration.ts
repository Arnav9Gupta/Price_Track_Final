import { isRenewal } from '../domain/deckHelpers';
import { latest } from '../domain/permissions';
import { stampMandatoryCola, validRegionalPct } from '../domain/renewalCola';
import type { AppDatabase, PricingCase, Version } from '../domain/types';
import type { ApiVersionColaSnapshot } from './apiTypes';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import { applyRenewalReviewHydration } from './liveRenewalHydration';

function applySnapToVersion(v: Version, snap: ApiVersionColaSnapshot, regionFallback?: string): Version {
  const region = snap.region_snapshot?.trim() || regionFallback || undefined;
  if (snap.cola_pct_invalid) {
    return { ...v, colaSnapshot: { pct: null, region }, mandatoryCola: true };
  }
  if (snap.cola_pct_display != null && Number.isFinite(Number(snap.cola_pct_display))) {
    return {
      ...v,
      colaSnapshot: { pct: Number(snap.cola_pct_display), region },
      mandatoryCola: true,
    };
  }
  return v;
}

export function applyVersionColaHydration(c: PricingCase, snapshots: ApiVersionColaSnapshot[]): PricingCase {
  if (!isRenewal(c) || !snapshots.length) return c;
  const byNum = new Map<number, ApiVersionColaSnapshot>();
  for (const snap of snapshots) {
    const n = snap.version_number != null ? Number(snap.version_number) : NaN;
    if (Number.isFinite(n) && !byNum.has(n)) byNum.set(n, snap);
  }
  const region = c.region || undefined;
  const vs = c.vs.map((v) => {
    const snap = byNum.get(v.n);
    return snap ? applySnapToVersion(v, snap, region) : v;
  });
  const working = latest({ ...c, vs });
  const workingSnap = byNum.get(working.n);
  if (!workingSnap && !validRegionalPct(working.colaSnapshot?.pct)) {
    const matching = snapshots.find((s) => Number(s.version_number) === working.n);
    if (matching) {
      const idx = vs.findIndex((row) => row.n === working.n);
      if (idx >= 0) vs[idx] = applySnapToVersion(vs[idx], matching, region);
    }
  }
  return { ...c, vs };
}

export function stampRenewalColaFromMaster(db: AppDatabase, c: PricingCase): PricingCase {
  if (!isRenewal(c)) return c;
  const v = latest(c);
  if (validRegionalPct(v.colaSnapshot?.pct)) return c;
  stampMandatoryCola(db, c, v);
  return c;
}

/** Align pricing-case version COLA fields with authoritative renewal-review API (post-save / bundle sync). */
export function syncPricingCaseRenewalColaFromReview(
  c: PricingCase,
  api: RenewalReviewApi | null | undefined,
): PricingCase {
  if (!api || !isRenewal(c)) return c;
  const targetN =
    api.version_number != null && Number.isFinite(Number(api.version_number))
      ? Number(api.version_number)
      : latest(c).n;
  const v = c.vs.find((row) => row.n === targetN);
  if (!v) return c;
  return applyRenewalReviewHydration(c, v, api);
}