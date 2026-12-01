import { totals } from './calc';
import { clone } from './format';
import { isRenewal } from './deckHelpers';
import { odcDefaults } from './odc';
import type { AppDatabase, PricingCase, Version, WorkCopy } from './types';

export function validRegionalPct(pct: unknown): pct is number {
  return typeof pct === 'number' && Number.isFinite(pct) && pct >= 0 && pct <= 100;
}

function normalizeRegionToken(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, ' ');
}

function colaRegionMatches(masterRegion: string, caseRegion: string | null | undefined): boolean {
  if (!caseRegion) return false;
  const m = normalizeRegionToken(masterRegion);
  const c = normalizeRegionToken(caseRegion);
  if (m === c) return true;
  if (m === 'india' && (c === 'india' || c === 'in')) return true;
  if (m === 'us' && (c === 'us' || c === 'usa' || c === 'united states' || c === 'delaware')) return true;
  if (m === 'latam' && (c.includes('latam') || c.includes('latin america') || c === 'brazil' || c.includes('paulo')))
    return true;
  if (m === 'apac' && (c === 'apac' || c.includes('asia pacific') || c.includes('asia-pacific'))) return true;
  if (m === 'europe' && (c === 'europe' || c === 'emea')) return true;
  if (
    m === 'north america' &&
    (c === 'north america' || c === 'namer' || c === 'americas' || c.includes('north america'))
  )
    return true;
  return false;
}

export function resolveColaMaster(db: AppDatabase, c: PricingCase) {
  const regions = db.cola || [];
  return regions.find((r) => colaRegionMatches(r.region, c.region)) ?? regions.find((r) => r.region === c.region) ?? regions[0];
}

/** Stamp regional COLA snapshot onto a renewal version (prototype mandatory COLA). */
export function stampMandatoryCola(db: AppDatabase, c: PricingCase, v: Version, force = false): boolean {
  if (!isRenewal(c)) return false;
  if (v.mandatoryCola && !force) return false;
  const master = resolveColaMaster(db, c);
  const oldReview = v.renewal?.review;
  v.colaSnapshot = master
    ? { pct: master.pct ?? null, region: master.region || c.region || undefined }
    : { region: c.region || undefined, pct: null };
  v.mandatoryCola = true;
  v.colaAppliedAt = new Date().toISOString();
  const defined = validRegionalPct(v.colaSnapshot.pct);
  v.renewal = {
    ...v.renewal,
    decision: defined ? 'applied' : 'pending',
    appliedPct: v.colaSnapshot.pct ?? undefined,
    appliedAt: v.colaAppliedAt,
    review: oldReview === 'Reviewed' ? 'Reviewed' : defined ? 'Pending' : 'Not requested',
    exception: null,
  };
  return true;
}

export function totalsWithRenewalCola(c: PricingCase, v: Version, work: WorkCopy, db?: AppDatabase) {
  const base = totals(
    work.on,
    work.off,
    work.bench,
    work.odc || odcDefaults(),
    !!work.legacyODC,
    Number(work.legacyAdditionalCost) || 0,
    db,
  );
  if (!isRenewal(c) || !v.mandatoryCola) {
    if (base.rev != null && v.discount) {
      const rev = base.rev * (1 - Number(v.discount) / 100);
      return { ...base, rev, cm: base.cost != null && rev > 0 ? (rev - base.cost) / rev : null };
    }
    return base;
  }
  const pct = v.colaSnapshot?.pct;
  if (!validRegionalPct(pct)) {
    return { ...base, rev: null, cm: null, colaPct: null as number | null, colaAmount: null as number | null, baseRevenue: base.rev };
  }
  const baseRevenue = base.rev;
  const colaAmount = baseRevenue == null ? null : (baseRevenue * pct) / 100;
  let rev = baseRevenue == null ? null : baseRevenue * (1 + pct / 100) * (1 - (Number(v.discount) || 0) / 100);
  const cm = base.cost != null && rev != null && rev > 0 ? (rev - base.cost) / rev : null;
  return { ...base, baseRevenue, colaPct: pct, colaAmount, rev, cm };
}

export function cloneColaSnapshot(v: Version) {
  return v.colaSnapshot ? clone(v.colaSnapshot) : null;
}