import { CATS, EXPS, HPM } from './constants';
import { odcDefaults, odcResult } from './odc';
import { clone } from './format';
import type { AppDatabase, ResourceRow, Version } from './types';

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
  const on = side === 'Onshore';
  return {
    cost,
    price,
    v: on
      ? { c1: cost, ctc: Math.round(cost * 2080), rph: price }
      : { c1: price, ctc: Math.round(cost * 2080), rph: cost },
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
      const base = lookup(side, r.cat, r.role, r.exp, db);
      m = base;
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

  const h = +r.ppl * +r.mo * HPM * (+r.bill / 100);
  let cost = h * m.cost;
  let rev = h * m.price;

  if (r.demoRateInputs) {
    if (r.demoRateInputs.cost != null) m = { ...m, cost: Number(r.demoRateInputs.cost) };
    if (r.demoRateInputs.price != null) m = { ...m, price: Number(r.demoRateInputs.price) };
    cost = h * m.cost;
    rev = h * m.price;
  }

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