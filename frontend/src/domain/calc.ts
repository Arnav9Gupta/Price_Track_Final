import { ANNUAL_HOURS, CATS, EXPS, HPM } from './constants';
import { resolveHoursPerMonth } from './resourceUtilization';

export type CalcOptions = { hoursPerMonth?: number | null };
import { odcDefaults, odcResult } from './odc';
import { clone } from './format';
import { normalizeLiveExperience } from '../live/liveResourceOptions';
import type { AppDatabase, ResourceRow, Version } from './types';

const CATEGORY_ALIASES: Record<string, string> = {
  AIML: 'AI/ML',
};

/** Live dropdown → prototype lookup role (undefined = no prototype reference). */
const LIVE_ROLE_MAP: Record<string, Record<string, string | undefined>> = {
  Analytics: {
    Analyst: 'Analyst',
    'Senior Analyst': 'Senior Analyst',
    'Lead Analyst': 'Lead Analyst',
  },
  'Data Engineering': {
    Analyst: 'Engineer',
    'Senior Analyst': 'Senior Engineer',
    'Lead Analyst': 'Architect',
  },
  BI: {
    Analyst: 'BI Developer',
    'Senior Analyst': 'BI Lead',
    'Lead Analyst': undefined,
  },
  AIML: {
    Analyst: 'ML Engineer',
    'Senior Analyst': 'Data Scientist',
    'Lead Analyst': 'Principal',
  },
};

export function prototypeExperience(exp: string): string {
  const n = normalizeLiveExperience(exp);
  if (!n) return '';
  return n.replace(/-/g, '\u2013');
}

export function resolvePrototypeCategory(cat: string): string {
  const t = cat.trim();
  return CATEGORY_ALIASES[t] ?? t;
}

export function resolvePrototypeRole(cat: string, role: string): string | null {
  const roleTrim = role.trim();
  const map = LIVE_ROLE_MAP[cat.trim()];
  if (map && roleTrim in map) {
    const mapped = map[roleTrim];
    return mapped ?? null;
  }
  return roleTrim;
}

export type ReferenceCost = {
  refCostPerHour: number;
  annualCtc: number;
};

function pickMasterCost(
  side: 'Onshore' | 'Offshore',
  category: string,
  role: string,
  experience: string,
  db?: AppDatabase,
): number | null {
  if (!db?.costMaster) return null;
  const expKey = normalizeLiveExperience(experience);
  const exact = costMasterKey(side, category.trim(), role.trim(), expKey);
  const entry = db.costMaster[exact];
  if (entry && Number.isFinite(entry.cost)) return entry.cost;
  return null;
}

function pickMasterPrice(
  side: 'Onshore' | 'Offshore',
  category: string,
  role: string,
  experience: string,
  db?: AppDatabase,
): number | null {
  if (!db?.costMaster) return null;
  const expKey = normalizeLiveExperience(experience);
  const exact = costMasterKey(side, category.trim(), role.trim(), expKey);
  const entry = db.costMaster[exact];
  if (entry?.price != null && Number.isFinite(entry.price)) return entry.price;
  return null;
}

/** Reference master selling rate ($/hr) — independent of effective row rates. */
export function resolveReferencePrice(
  side: 'Onshore' | 'Offshore',
  cat: string,
  role: string,
  exp: string,
  db?: AppDatabase,
): number | null {
  if (!cat.trim() || !(role || '').trim() || !normalizeLiveExperience(exp)) return null;
  const fromMaster = pickMasterPrice(side, cat, role, exp, db);
  if (fromMaster != null) return fromMaster;
  if (db?.costMasterConfigured) return null;
  const roleResolved = resolvePrototypeRole(cat, role);
  const catResolved = resolvePrototypeCategory(cat);
  const expResolved = prototypeExperience(String(exp));
  if (!roleResolved || !expResolved) return null;
  const m = lookup(side, catResolved, roleResolved, expResolved, db);
  return m?.price ?? null;
}

/** Reference master hourly cost and Annual CTC (reference × 1920) — master lookup only. */
export function resolveReferenceCost(
  side: 'Onshore' | 'Offshore',
  cat: string,
  role: string,
  exp: string,
  db?: AppDatabase,
): ReferenceCost | null {
  if (!cat.trim() || !(role || '').trim() || !normalizeLiveExperience(exp)) return null;

  const fromMaster = pickMasterCost(side, cat, role, exp, db);
  if (fromMaster != null) {
    return { refCostPerHour: fromMaster, annualCtc: Math.round(fromMaster * ANNUAL_HOURS) };
  }

  if (db?.costMasterConfigured) return null;

  const roleResolved = resolvePrototypeRole(cat, role);
  const catResolved = resolvePrototypeCategory(cat);
  const expResolved = prototypeExperience(exp);
  if (!roleResolved || !expResolved) return null;

  const m = lookup(side, catResolved, roleResolved, expResolved, db);
  if (!m) return null;
  return { refCostPerHour: m.cost, annualCtc: Math.round(m.cost * ANNUAL_HOURS) };
}

export function costMasterKey(side: 'Onshore' | 'Offshore', cat: string, role: string, exp: string) {
  return [side, cat, role, exp].join('|');
}

export function lookup(side: 'Onshore' | 'Offshore', cat: string, role: string, exp: string, db?: AppDatabase) {
  const rs = CATS[cat];
  if (!rs) return null;
  const ri = rs.indexOf(role);
  const ej = EXPS.indexOf(exp as (typeof EXPS)[number]);
  if (ri < 0 || ej < 0) return null;
  if (side === 'Offshore' && role === 'Principal' && exp === '10+ yrs') return null;
  const ci = Object.keys(CATS).indexOf(cat);
  const on = side === 'Onshore';
  const c = Math.round((on ? 48 + ri * 9 + ej * 12 + ci * 2 : 14 + ri * 3.5 + ej * 4.5 + ci * 0.5) * 100) / 100;
  const p = Math.round(c * (on ? 1.95 : 2.1) * 100) / 100;
  let m = on
    ? { cost: c, price: p, v: { c1: c, ctc: Math.round(c * ANNUAL_HOURS), rph: p } }
    : { cost: c, price: p, v: { c1: p, ctc: Math.round(c * ANNUAL_HOURS), rph: c } };
  const entry = db?.costMaster?.[costMasterKey(side, cat, role, exp)];
  if (entry) {
    m = clone(m);
    m.cost = entry.cost;
    m.v = { ...m.v, ctc: Math.round(entry.cost * ANNUAL_HOURS) };
    if (on) m.v.c1 = entry.cost;
    else m.v.rph = entry.cost;
  }
  return m;
}

export type CalcRowResult = {
  err?: 'select' | 'input';
  refMissing?: boolean;
  m?: { cost: number; price: number; v?: Record<string, number> } | null;
  cost?: number;
  rev?: number;
  unused?: number;
  unusedCost?: number;
  coveragePending?: boolean;
};

function sqlBackedResourceRow(r: ResourceRow): boolean {
  const role = (r.role || r.roleLabel || '').trim();
  return !!role && !r.cat;
}

function ratesFromSnapshot(r: ResourceRow, _side: 'Onshore' | 'Offshore') {
  const snap = r.rateSnapshot;
  if (!snap) return null;
  const cost = snap.cost != null && Number.isFinite(snap.cost) ? snap.cost : null;
  const price = snap.price != null && Number.isFinite(snap.price) ? snap.price : null;
  if (cost == null && price == null) return null;
  return { cost, price, v: {} as Record<string, number> };
}

function hasEffectiveRateSource(r: ResourceRow, side: 'Onshore' | 'Offshore'): boolean {
  return ratesFromSnapshot(r, side) != null || hasManualRateInput(r);
}

function displayRates(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  cost: number,
  price: number,
  _db?: AppDatabase,
) {
  const on = side === 'Onshore';
  const annualCtc = Number.isFinite(cost) ? Math.round(cost * ANNUAL_HOURS) : NaN;
  return {
    cost,
    price,
    v: {
      c1: on ? cost : price,
      rph: on ? price : cost,
      ctc: annualCtc,
    },
  };
}

function hasManualRateInput(r: ResourceRow): boolean {
  const d = r.demoRateInputs;
  if (!d) return false;
  return (
    (d.cost != null && Number.isFinite(Number(d.cost))) ||
    (d.price != null && Number.isFinite(Number(d.price)))
  );
}

function effectiveRates(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  db?: AppDatabase,
  mode?: import('../context/AppDataContext').AppDataMode,
): { cost: number | null; price: number | null; fromMaster: { cost: number; price: number } | null } {
  if (mode === 'live') {
    const snapCost = r.rateSnapshot?.cost;
    const cost =
      snapCost != null && Number.isFinite(Number(snapCost)) ? Number(snapCost) : null;
    let price: number | null = null;
    if (r.demoRateInputs?.price != null && Number.isFinite(Number(r.demoRateInputs.price))) {
      price = Number(r.demoRateInputs.price);
    } else if (r.rateSnapshot?.price != null && Number.isFinite(r.rateSnapshot.price)) {
      price = r.rateSnapshot.price;
    }
    return { cost, price, fromMaster: null };
  }
  if (r.demoRateOverride) {
    let cost: number | null = null;
    let price: number | null = null;
    const di = r.demoRateInputs;
    const lockCost = db?.costMasterConfigured === true;
    if (!lockCost) {
      if (di?.cost != null && Number.isFinite(Number(di.cost))) cost = Number(di.cost);
      else if (r.rateSnapshot?.cost != null && Number.isFinite(r.rateSnapshot.cost)) cost = r.rateSnapshot.cost;
    }
    if (di?.price != null && Number.isFinite(Number(di.price))) price = Number(di.price);
    else if (r.rateSnapshot?.price != null && Number.isFinite(r.rateSnapshot.price)) price = r.rateSnapshot.price;
    if (lockCost) {
      const role = (r.role || r.roleLabel || '').trim();
      const cat = r.cat.trim();
      const exp = normalizeLiveExperience(String(r.exp));
      const mc = cat && role && exp ? pickMasterCost(side, cat, role, exp, db) : null;
      if (mc != null) cost = mc;
    }
    const fromMaster =
      lockCost && cost != null && price != null ? ({ cost, price } as { cost: number; price: number }) : null;
    return { cost, price, fromMaster };
  }
  const snap = ratesFromSnapshot(r, side);
  if (snap) {
    return { cost: snap.cost, price: snap.price, fromMaster: null };
  }
  if (r.demoRateInputs) {
    const c = r.demoRateInputs.cost;
    const p = r.demoRateInputs.price;
    return {
      cost: c != null && Number.isFinite(Number(c)) ? Number(c) : null,
      price: p != null && Number.isFinite(Number(p)) ? Number(p) : null,
      fromMaster: null,
    };
  }
  if (r.scenarioPinnedRate && r.rateSnapshot) {
    const cost = r.rateSnapshot.cost;
    const price = r.rateSnapshot.price;
    return {
      cost: cost != null && Number.isFinite(cost) ? cost : null,
      price: price != null && Number.isFinite(price) ? price : null,
      fromMaster: null,
    };
  }
  const role = (r.role || r.roleLabel || '').trim();
  const cat = r.cat.trim();
  const exp = normalizeLiveExperience(String(r.exp));
  if (cat && role && exp) {
    const mc = pickMasterCost(side, cat, role, exp, db);
    const mp = pickMasterPrice(side, cat, role, exp, db);
    if (mc != null && mp != null) return { cost: mc, price: mp, fromMaster: { cost: mc, price: mp } };
  }
  if (!db?.costMasterConfigured && !sqlBackedResourceRow(r)) {
    const protoRole = resolvePrototypeRole(r.cat, role);
    const base =
      protoRole &&
      lookup(side, resolvePrototypeCategory(r.cat), protoRole, prototypeExperience(String(r.exp)), db);
    if (base) return { cost: base.cost, price: base.price, fromMaster: null };
  }
  return { cost: null, price: null, fromMaster: null };
}

export type EffectiveResourceRates = {
  cost: number | null;
  price: number | null;
  fromMaster: boolean;
};

/** Authoritative effective $/hr for display, validation, and scenario persistence. */
export function resolveEffectiveResourceRates(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  db?: AppDatabase,
  mode?: import('../context/AppDataContext').AppDataMode,
): EffectiveResourceRates {
  const rates = effectiveRates(side, r, db, mode);
  let cost = rates.cost;
  let price = rates.price;
  if (r.demoRateInputs) {
    const lockCost = mode === 'live' || db?.costMasterConfigured === true;
    if (
      !lockCost &&
      r.demoRateInputs.cost != null &&
      Number.isFinite(Number(r.demoRateInputs.cost))
    ) {
      cost = Number(r.demoRateInputs.cost);
    }
    if (r.demoRateInputs.price != null && Number.isFinite(Number(r.demoRateInputs.price))) {
      price = Number(r.demoRateInputs.price);
    }
  }
  return {
    cost: cost != null && Number.isFinite(cost) ? cost : null,
    price: price != null && Number.isFinite(price) ? price : null,
    fromMaster: rates.fromMaster != null,
  };
}

export function calcRow(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  db?: AppDatabase,
  mode?: import('../context/AppDataContext').AppDataMode,
  calcOptions?: CalcOptions,
): CalcRowResult {
  const hpmExplicit = calcOptions?.hoursPerMonth;
  const hpm =
    hpmExplicit === null
      ? null
      : resolveHoursPerMonth(hpmExplicit);
  const role = (r.role || r.roleLabel || '').trim();
  const manualRates = hasManualRateInput(r);
  const rateSource = hasEffectiveRateSource(r, side);

  if (!rateSource) {
    if (!sqlBackedResourceRow(r)) {
      if (!r.cat || !role || !r.exp) return { err: 'select' };
    } else if (!role) {
      return { err: 'select' };
    }
  } else if (!rateSource && manualRates && !role && sqlBackedResourceRow(r)) {
    return { err: 'select' };
  }

  const { cost: effCost, price: effPrice } = resolveEffectiveResourceRates(side, r, db, mode);

  const bad =
    [r.ppl, r.mo, r.bill].some((x) => x === '' || x == null || isNaN(+x) || +x < 0) ||
    +r.bill > 100 ||
    +r.ppl <= 0 ||
    +r.mo <= 0;
  if (bad) {
    const stubCost = effCost ?? 0;
    const stubPrice = effPrice ?? 0;
    return {
      err: 'input',
      m: displayRates(side, r, stubCost, stubPrice, db),
      refMissing: resolveReferenceCost(side, r.cat, role, String(r.exp), db) == null,
    };
  }

  let refMissing =
    resolveReferenceCost(side, r.cat, role, String(r.exp), db) == null &&
    !!r.cat &&
    !!role &&
    !!normalizeLiveExperience(String(r.exp));
  if (
    (hasManualRateInput(r) || r.demoRateOverride) &&
    (Number.isFinite(effCost as number) || Number.isFinite(effPrice as number))
  ) {
    refMissing = false;
  }

  const displayCost = effCost ?? NaN;
  const displayPrice = effPrice ?? NaN;
  const m = displayRates(
    side,
    r,
    Number.isFinite(displayCost) ? displayCost : NaN,
    Number.isFinite(displayPrice) ? displayPrice : NaN,
    db,
  );

  if (hpm === null) {
    return {
      err: 'input',
      m: displayRates(
        side,
        r,
        Number.isFinite(effCost as number) ? (effCost as number) : NaN,
        Number.isFinite(effPrice as number) ? (effPrice as number) : NaN,
        db,
      ),
      refMissing,
    };
  }
  const available = +r.ppl * +r.mo * hpm;
  const billable = available * (+r.bill / 100);
  const unused = 100 - Number(r.bill);
  const coveredYes = r.covered === 'Yes';
  const cost = Number.isFinite(effCost!) ? billable * (effCost as number) : undefined;
  const rev = Number.isFinite(effPrice!) ? billable * (effPrice as number) : undefined;
  const unusedHours = Math.max(0, available - billable);
  const chargeableUnused =
    coveredYes && unused > 0 && Number.isFinite(effCost!) ? unusedHours * (effCost as number) : 0;
  const coveragePending = unused > 0 && r.covered !== 'Yes' && r.covered !== 'No';

  return {
    m,
    cost,
    rev,
    unused,
    unusedCost: chargeableUnused,
    coveragePending,
    refMissing,
  };
}

export type Totals = {
  rows: number;
  on: SideTotals;
  off: SideTotals;
  sub: number | null;
  bench: number | null;
  benchBase: number | null;
  chargeableUnused: number | null;
  cost: number | null;
  rev: number | null;
  cm: number | null;
  people: number;
  odc?: ReturnType<typeof odcResult>;
  resourceCost?: number | null;
};

type SideTotals = {
  people: number;
  err?: CalcRowResult;
  cost: number | null;
  rev: number | null;
  cm: number | null;
  n: number;
};

export function versionSig(v: Pick<Version, 'on' | 'off' | 'bench' | 'odc'>): string {
  return JSON.stringify([JSON.stringify([v.on, v.off, v.bench]), v.odc ?? odcDefaults()]);
}

export function totals(
  on: ResourceRow[],
  off: ResourceRow[],
  bench: string | number,
  odcRows = odcDefaults(),
  legacyODC = false,
  legacyAdditionalCost = 0,
  db?: AppDatabase,
  calcOptions?: CalcOptions,
): Totals {
  const side = (s: 'Onshore' | 'Offshore', a: ResourceRow[]) => {
    if (a.length === 0) {
      return { people: 0, cost: 0, rev: 0, cm: null, n: 0 };
    }
    const xs = a.map((r) => calcRow(s, r, db, undefined, calcOptions));
    const cost = xs.every((x) => x.cost == null) ? null : xs.reduce((p, x) => p + (x.cost ?? 0), 0);
    const rev = xs.every((x) => x.rev == null) ? null : xs.reduce((p, x) => p + (x.rev ?? 0), 0);
    const cm = cost != null && rev != null && rev > 0 ? (rev - cost) / rev : null;
    return {
      people: a.reduce((p, r) => p + (isNaN(+r.ppl) || r.ppl === '' ? 0 : +r.ppl), 0),
      err: xs.find((x) => x.err),
      cost,
      rev,
      cm,
      n: a.length,
    };
  };

  const onRows = on.map((r) => calcRow('Onshore', r, db, undefined, calcOptions));
  const offRows = off.map((r) => calcRow('Offshore', r, db, undefined, calcOptions));
  const chargeableUnused =
    [...onRows, ...offRows].every((x) => x.unusedCost == null)
      ? null
      : [...onRows, ...offRows].reduce((p, x) => p + (x.unusedCost ?? 0), 0);
  const t: Totals = { rows: on.length + off.length, on: side('Onshore', on), off: side('Offshore', off) } as Totals;
  const sub = t.on.cost != null && t.off.cost != null ? t.on.cost + t.off.cost : null;
  t.sub = sub;
  t.chargeableUnused = chargeableUnused;
  t.benchBase = sub != null && t.rows > 0 ? sub * (+bench || 0) / 100 : null;
  t.bench =
    t.benchBase != null && chargeableUnused != null ? t.benchBase + chargeableUnused : t.benchBase;
  t.resourceCost = sub != null && t.bench != null ? sub + t.bench : null;

  const odc = odcResult(odcRows, legacyODC);
  if (legacyODC && legacyAdditionalCost) odc.cost = legacyAdditionalCost;
  t.odc = odc;
  t.cost = t.resourceCost === null || odc.cost === null ? null : t.resourceCost + odc.cost;
  t.rev = t.on.rev != null && t.off.rev != null ? t.on.rev + t.off.rev : null;
  t.cm = t.cost != null && t.rev != null && t.rev > 0 ? (t.rev - t.cost) / t.rev : null;
  t.people = t.on.people + t.off.people;
  return t;
}