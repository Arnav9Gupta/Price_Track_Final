import { CATS, EXPS, HPM } from './constants';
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

/** Reference master hourly cost and Annual CTC (reference × 2080) — not editable row rates. */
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
    return { refCostPerHour: fromMaster, annualCtc: Math.round(fromMaster * 2080) };
  }

  if (db?.costMasterConfigured) return null;

  const roleResolved = resolvePrototypeRole(cat, role);
  const catResolved = resolvePrototypeCategory(cat);
  const expResolved = prototypeExperience(exp);
  if (!roleResolved || !expResolved) return null;

  const m = lookup(side, catResolved, roleResolved, expResolved, db);
  if (!m) return null;
  return { refCostPerHour: m.cost, annualCtc: Math.round(m.cost * 2080) };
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
    ? { cost: c, price: p, v: { c1: c, ctc: Math.round(c * 2080), rph: p } }
    : { cost: c, price: p, v: { c1: p, ctc: Math.round(c * 2080), rph: c } };
  const entry = db?.costMaster?.[costMasterKey(side, cat, role, exp)];
  if (entry) {
    m = clone(m);
    m.cost = entry.cost;
    m.v = { ...m.v, ctc: Math.round(entry.cost * 2080) };
    if (on) m.v.c1 = entry.cost;
    else m.v.rph = entry.cost;
  }
  return m;
}

export type CalcRowResult = {
  err?: 'select' | 'rate' | 'input';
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

function ratesFromSnapshot(r: ResourceRow, side: 'Onshore' | 'Offshore') {
  const snap = r.rateSnapshot;
  if (!snap) return null;
  const cost = Number.isFinite(snap.cost) ? snap.cost : null;
  const price = Number.isFinite(snap.price) ? snap.price : null;
  if (cost == null || price == null) return null;
  return { cost, price, v: {} as Record<string, number> };
}

function displayRates(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  cost: number,
  price: number,
  db?: AppDatabase,
) {
  const on = side === 'Onshore';
  const ref = resolveReferenceCost(side, r.cat, (r.role || r.roleLabel || '').trim(), String(r.exp), db);
  return {
    cost,
    price,
    v: {
      c1: on ? cost : price,
      rph: on ? price : cost,
      ctc: ref?.annualCtc ?? NaN,
    },
    refCost: ref?.refCostPerHour ?? null,
  };
}

export function calcRow(side: 'Onshore' | 'Offshore', r: ResourceRow, db?: AppDatabase): CalcRowResult {
  if (r.demoRateOverride && r.demoRateInputs && ['cost', 'price'].some((k) => r.demoRateInputs![k as 'cost' | 'price'] == null)) {
    return { err: 'rate', m: r.rateSnapshot ?? null };
  }

  let m = r.scenarioPinnedRate && r.rateSnapshot ? r.rateSnapshot : null;
  if (!m) {
    m = ratesFromSnapshot(r, side);
  }
  if (!m) {
    if (sqlBackedResourceRow(r)) {
      m = ratesFromSnapshot(r, side);
    } else {
      const protoRole = resolvePrototypeRole(r.cat, r.role || r.roleLabel || '');
      const base =
        protoRole &&
        lookup(
          side,
          resolvePrototypeCategory(r.cat),
          protoRole,
          prototypeExperience(String(r.exp)),
          db,
        );
      m = base ? { cost: base.cost, price: base.price, v: {} } : null;
    }
  } else {
    m = { cost: m.cost, price: m.price, v: m.v ?? {} };
  }

  const bad =
    [r.ppl, r.mo, r.bill].some((x) => x === '' || x == null || isNaN(+x) || +x < 0) ||
    +r.bill > 100 ||
    !Number.isInteger(+r.ppl);

  const role = (r.role || r.roleLabel || '').trim();
  const savedRates = ratesFromSnapshot(r, side) != null;
  if (!savedRates) {
    if (!sqlBackedResourceRow(r)) {
      if (!r.cat || !r.role || !r.exp) return { err: 'select', m };
    } else if (!role) {
      return { err: 'select', m };
    }
  } else if (!role) {
    return { err: 'select', m };
  }
  if (!m) return { err: 'rate', m };
  if (bad) return { err: 'input', m };

  let effCost = m.cost;
  let effPrice = m.price;
  if (r.demoRateInputs) {
    if (r.demoRateInputs.cost != null) effCost = Number(r.demoRateInputs.cost);
    if (r.demoRateInputs.price != null) effPrice = Number(r.demoRateInputs.price);
  }
  m = displayRates(side, r, effCost, effPrice, db);

  const h = +r.ppl * +r.mo * HPM * (+r.bill / 100);
  let cost = h * effCost;
  let rev = h * effPrice;

  const unused = 100 - Number(r.bill);
  const extra =
    unused > 0 && r.covered === 'No'
      ? Number(r.ppl) * Number(r.mo) * HPM * (unused / 100) * m.cost
      : 0;
  const coveragePending = unused > 0 && r.covered !== 'Yes' && r.covered !== 'No';

  return { m, cost: cost + extra, rev, unused, unusedCost: extra, coveragePending };
}

export type Totals = {
  rows: number;
  on: SideTotals;
  off: SideTotals;
  sub: number | null;
  bench: number | null;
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
): Totals {
  const side = (s: 'Onshore' | 'Offshore', a: ResourceRow[]) => {
    const xs = a.map((r) => calcRow(s, r, db));
    return {
      people: a.reduce((p, r) => p + (isNaN(+r.ppl) || r.ppl === '' ? 0 : +r.ppl), 0),
      err: xs.find((x) => x.err),
      cost: xs.some((x) => x.err) ? null : xs.reduce((p, x) => p + (x.cost ?? 0), 0),
      rev: xs.some((x) => x.err) ? null : xs.reduce((p, x) => p + (x.rev ?? 0), 0),
      n: a.length,
    };
  };

  const t: Totals = { rows: on.length + off.length, on: side('Onshore', on), off: side('Offshore', off) } as Totals;
  const ok = t.on.cost != null && t.off.cost != null && t.rows > 0;
  t.sub = ok ? t.on.cost! + t.off.cost! : null;
  t.bench = ok ? Math.round(t.sub! * (+bench || 0) / 100) : null;
  t.resourceCost = ok ? t.sub! + (t.bench ?? 0) : null;

  const odc = odcResult(odcRows, legacyODC);
  if (legacyODC && legacyAdditionalCost) odc.cost = legacyAdditionalCost;
  t.odc = odc;
  t.cost =
    t.resourceCost === null || odc.cost === null ? null : t.resourceCost + odc.cost;
  t.rev = ok ? t.on.rev! + t.off.rev! : null;
  t.cm = t.cost != null && t.rev != null && t.rev > 0 ? (t.rev - t.cost) / t.rev : null;
  t.people = t.on.people + t.off.people;
  return t;
}