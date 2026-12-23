import { calcRow, totals, versionSig } from './calc';
import { odcDefaults } from './odc';
import { clone } from './format';
import type { PricingCase, ResourceRow, ScenarioEntry, ScenarioInputs, Version, WorkCopy } from './types';

export function scenarioRows(side: 'Onshore' | 'Offshore', rows: ResourceRow[]): ResourceRow[] {
  return clone(rows).map((r) => {
    const resolved = calcRow(side, r).m;
    if (resolved) {
      r.rateSnapshot = clone(resolved);
      r.rateKey = [r.cat, r.role, r.exp].join('|');
      r.scenarioPinnedRate = true;
    }
    return r;
  });
}

export function scenarioInputs(c: PricingCase, v: Version, w: WorkCopy): ScenarioInputs {
  return {
    on: scenarioRows('Onshore', w.on),
    off: scenarioRows('Offshore', w.off),
    bench: w.bench,
    odc: clone(w.odc || odcDefaults()),
    legacyODC: !!w.legacyODC,
    legacyAdditionalCost: Number(w.legacyAdditionalCost) || 0,
    discount: v.discount || 0,
    colaSnapshot: clone(v.colaSnapshot ?? null),
    gm: v.gm ?? null,
    gmSource: v.gmSource || '',
  };
}

export function scenarioFingerprint(inputs: ScenarioInputs): string {
  const numeric = (x: unknown) =>
    x === '' || x == null ? '' : Number.isFinite(Number(x)) ? String(Number(x)) : String(x);
  const requirement = (r: ResourceRow) => ({
    category: r.cat || '',
    role: r.role || '',
    experience: r.exp || '',
    people: numeric(r.ppl),
    months: numeric(r.mo),
    billability: numeric(r.bill),
    unusedCapacityCovered: Number(r.bill) === 100 ? '' : r.covered || '',
    notes: r.notes || '',
    cost: r.rateSnapshot?.cost == null ? '' : numeric(r.rateSnapshot.cost),
    sellingRate: r.rateSnapshot?.price == null ? '' : numeric(r.rateSnapshot.price),
  });
  return JSON.stringify({
    on: inputs.on.map(requirement),
    off: inputs.off.map(requirement),
    bench: numeric(inputs.bench),
    otherCosts: inputs.odc.map((r) => ({
      item: r.item,
      quantity: numeric(r.quantity),
      unitCost: numeric(r.unitCost),
      months: numeric(r.months),
      notes: r.notes || '',
    })),
    legacyODC: !!inputs.legacyODC,
    legacyAdditionalCost: numeric(inputs.legacyAdditionalCost),
    discount: numeric(inputs.discount),
    regionalCola: numeric(inputs.colaSnapshot?.pct),
    gm: numeric(inputs.gm),
    gmSource: inputs.gmSource || '',
  });
}

export function scenarioResult(c: PricingCase, v: Version, w: WorkCopy) {
  const t = totals(w.on, w.off, w.bench, w.odc, w.legacyODC, w.legacyAdditionalCost);
  return { cost: t.cost, rev: t.rev, cm: t.cm, gm: v.gm ?? null };
}

export function makeScenario(c: PricingCase, v: Version, w: WorkCopy): ScenarioEntry {
  return {
    inputs: scenarioInputs(c, v, w),
    result: scenarioResult(c, v, w),
    created: new Date().toISOString(),
  };
}

export function ensureScenarioBase(c: PricingCase, v: Version): ScenarioEntry {
  if (v.baseScenarioDeleted) return v.scenarioBase!;
  if (!v.scenarioBase) {
    v.scenarioBase = makeScenario(
      c,
      v,
      {
        on: v.on,
        off: v.off,
        bench: v.bench,
        odc: v.odc || odcDefaults(),
        legacyODC: !!v.legacyODC,
        legacyAdditionalCost: Number(v.legacyAdditionalCost) || 0,
      },
    );
    v.scenarios ??= [];
  }
  return v.scenarioBase;
}

export function scenarioIdentity(v: Version): void {
  v.scenarios ??= [];
  let next = 1;
  const used = new Set<number>();
  for (const s of v.scenarios) {
    if (Number.isSafeInteger(s.scenarioId) && s.scenarioId! > 0 && !used.has(s.scenarioId!)) {
      used.add(s.scenarioId!);
      next = Math.max(next, s.scenarioId! + 1);
    }
  }
  for (const s of v.scenarios) {
    if (!Number.isSafeInteger(s.scenarioId) || s.scenarioId! <= 0 || used.has(s.scenarioId!)) {
      while (used.has(next)) next++;
      s.scenarioId = next++;
      used.add(s.scenarioId);
    }
  }
  v.scenarioNext = Math.max(v.scenarioNext || 1, next);
}

export function workFromScenarioInputs(inputs: ScenarioInputs): WorkCopy {
  return {
    on: clone(inputs.on),
    off: clone(inputs.off),
    bench: inputs.bench,
    odc: clone(inputs.odc),
    legacyODC: !!inputs.legacyODC,
    legacyAdditionalCost: Number(inputs.legacyAdditionalCost) || 0,
    capturedHoursPerMonth: inputs.hoursPerMonth ?? null,
  };
}

export function scenarioResultFromInputs(c: PricingCase, v: Version, inputs: ScenarioInputs) {
  const w = workFromScenarioInputs(inputs);
  const snapV: Version = {
    ...v,
    discount: inputs.discount,
    colaSnapshot: inputs.colaSnapshot ?? null,
    gm: inputs.gm,
  };
  return scenarioResult(c, snapV, w);
}

export function workSig(w: WorkCopy): string {
  return versionSig({
    on: w.on,
    off: w.off,
    bench: w.bench,
    odc: w.odc,
  });
}