import { isRenewal } from '../domain/deckHelpers';
import { latest } from '../domain/permissions';
import { stampMandatoryCola, validRegionalPct } from '../domain/renewalCola';
import type { AppDatabase, PricingCase } from '../domain/types';
import type { ApiVersionColaSnapshot } from './apiTypes';

export function applyVersionColaHydration(c: PricingCase, snapshots: ApiVersionColaSnapshot[]): PricingCase {
  if (!isRenewal(c) || !snapshots.length) return c;
  const v = latest(c);
  const snap = snapshots[0];
  const region = snap.region_snapshot?.trim() || c.region || undefined;
  if (snap.cola_pct_invalid) {
    v.colaSnapshot = { pct: null, region };
    v.mandatoryCola = true;
    return c;
  }
  if (snap.cola_pct_display != null && Number.isFinite(Number(snap.cola_pct_display))) {
    v.colaSnapshot = { pct: Number(snap.cola_pct_display), region };
    v.mandatoryCola = true;
  }
  return c;
}

export function stampRenewalColaFromMaster(db: AppDatabase, c: PricingCase): PricingCase {
  if (!isRenewal(c)) return c;
  const v = latest(c);
  if (validRegionalPct(v.colaSnapshot?.pct)) return c;
  stampMandatoryCola(db, c, v);
  return c;
}