import { isRenewal } from '../domain/deckHelpers';
import { latest } from '../domain/permissions';
import { stampMandatoryCola, validRegionalPct } from '../domain/renewalCola';
import type { AppDatabase, PricingCase, Version } from '../domain/types';
import type { ApiVersionColaSnapshot } from './apiTypes';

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
    const fallback = snapshots.find((s) => Number(s.version_number) === working.n) ?? snapshots[0];
    if (fallback && fallback !== workingSnap) {
      const idx = vs.findIndex((row) => row.n === working.n);
      if (idx >= 0) vs[idx] = applySnapToVersion(vs[idx], fallback, region);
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