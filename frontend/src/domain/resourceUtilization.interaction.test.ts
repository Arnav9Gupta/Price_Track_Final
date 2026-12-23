import { describe, expect, it } from 'vitest';
import { calcRow } from './calc';
import {
  applyUtilizationRelatedField,
  deriveUtilizationMetrics,
  resolveHoursPerMonth,
} from './resourceUtilization';

const baseRow = {
  id: 'r1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '3',
  mo: '6',
  bill: '80',
  covered: 'Yes',
  rateSnapshot: { cost: 50, price: 100 },
};

const HPM = 160;
const AVAILABLE = 2880;

function financials(bill: string, covered = 'Yes') {
  return calcRow('Onshore', { ...baseRow, bill, covered }, undefined, undefined, { hoursPerMonth: HPM });
}

describe('resourceUtilization bidirectional edits', () => {
  it('derives hour fields from authoritative utilization percent', () => {
    const m = deriveUtilizationMetrics({ ppl: 3, mo: 6, bill: 80 }, HPM);
    expect(m.available).toBe(AVAILABLE);
    expect(m.hoursUsed).toBe(2304);
    expect(m.unusedPct).toBe(20);
    expect(m.unusedHours).toBe(576);
  });

  it('matches specification table for utilization 80%', () => {
    const m = deriveUtilizationMetrics({ ppl: 3, mo: 6, bill: 80 }, HPM);
    expect(m.utilizationPct).toBe(80);
    expect(m.hoursUsed).toBe(2304);
    expect(m.unusedPct).toBe(20);
    expect(m.unusedHours).toBe(576);
  });

  it('recalculates from total hours used input', () => {
    const row = applyUtilizationRelatedField(baseRow, 'hoursUsed', '1440', HPM);
    const m = deriveUtilizationMetrics(row, HPM);
    expect(m.utilizationPct).toBe(50);
    expect(m.hoursUsed).toBe(1440);
    expect(m.unusedPct).toBe(50);
    expect(m.unusedHours).toBe(1440);
  });

  it('recalculates from unused capacity percent input', () => {
    const row = applyUtilizationRelatedField(baseRow, 'unused', '25', HPM);
    const m = deriveUtilizationMetrics(row, HPM);
    expect(m.utilizationPct).toBe(75);
    expect(m.hoursUsed).toBe(2160);
    expect(m.unusedHours).toBe(720);
  });

  it('recalculates from unused hours input', () => {
    const row = applyUtilizationRelatedField(baseRow, 'unusedHrs', '288', HPM);
    const m = deriveUtilizationMetrics(row, HPM);
    expect(m.utilizationPct).toBe(90);
    expect(m.hoursUsed).toBe(2592);
    expect(m.unusedPct).toBe(10);
  });

  it('handles 100% and 0% utilization', () => {
    let row = applyUtilizationRelatedField(baseRow, 'bill', '100', HPM);
    let m = deriveUtilizationMetrics(row, HPM);
    expect(m.hoursUsed).toBe(AVAILABLE);
    expect(m.unusedHours).toBe(0);

    row = applyUtilizationRelatedField(baseRow, 'bill', '0', HPM);
    m = deriveUtilizationMetrics(row, HPM);
    expect(m.hoursUsed).toBe(0);
    expect(m.unusedHours).toBe(AVAILABLE);
  });

  it('retains utilization when people changes', () => {
    const row = applyUtilizationRelatedField(baseRow, 'ppl', '4', HPM);
    const m = deriveUtilizationMetrics(row, HPM);
    expect(m.available).toBe(3840);
    expect(m.utilizationPct).toBe(80);
    expect(m.hoursUsed).toBe(3072);
    expect(m.unusedHours).toBe(768);
  });

  it('uses configurable hours per month', () => {
    const m = deriveUtilizationMetrics({ ppl: 1, mo: 1, bill: 50 }, 168);
    expect(m.available).toBe(168);
    expect(m.hoursUsed).toBe(84);
  });

  it('does not divide by zero when effort incomplete', () => {
    const m = deriveUtilizationMetrics({ ppl: '', mo: 6, bill: 80 }, HPM);
    expect(m.hoursUsed).toBeNull();
    expect(m.unusedHours).toBeNull();
  });
});

describe('financial equivalence (billability_pct is sole persisted driver)', () => {
  const baseline = financials('80');

  it('produces identical costs for equivalent utilization inputs', () => {
    const fromHours = financials(
      String(applyUtilizationRelatedField(baseRow, 'hoursUsed', '2304', HPM).bill),
    );
    const fromUnused = financials(
      String(applyUtilizationRelatedField(baseRow, 'unused', '20', HPM).bill),
    );
    const fromUnusedHrs = financials(
      String(applyUtilizationRelatedField(baseRow, 'unusedHrs', '576', HPM).bill),
    );
    for (const r of [fromHours, fromUnused, fromUnusedHrs]) {
      expect(r.cost).toBe(baseline.cost);
      expect(r.rev).toBe(baseline.rev);
      expect(r.unusedCost).toBe(baseline.unusedCost);
    }
  });

  it('chargeable unused differs when coverage is No at same utilization', () => {
    const yes = financials('80', 'Yes');
    const no = financials('80', 'No');
    expect(yes.unusedCost).toBeGreaterThan(0);
    expect(no.unusedCost).toBe(0);
    expect(yes.cost).toBe(no.cost);
  });
});

describe('equivalent inputs at 176 hours per month', () => {
  const HPM = 176;
  const baseRow = {
    id: 'r1',
    cat: 'Analytics',
    role: 'Analyst',
    exp: '3-5 yrs',
    ppl: '3',
    mo: '6',
    bill: '80',
    covered: 'Yes',
    rateSnapshot: { cost: 50, price: 100 },
  };

  it('matches financial totals across utilization entry paths', () => {
    const baseline = calcRow('Onshore', baseRow, undefined, undefined, { hoursPerMonth: HPM });
    const available = 3 * 6 * HPM;
    const hoursUsedTarget = (available * 80) / 100;
    const rowHours = applyUtilizationRelatedField(baseRow, 'hoursUsed', String(hoursUsedTarget), HPM);
    const rowUnused = applyUtilizationRelatedField(baseRow, 'unused', '20', HPM);
    const rowUnusedHrs = applyUtilizationRelatedField(baseRow, 'unusedHrs', String(available - hoursUsedTarget), HPM);
    for (const row of [rowHours, rowUnused, rowUnusedHrs]) {
      const fin = calcRow('Onshore', row, undefined, undefined, { hoursPerMonth: HPM });
      expect(fin.cost).toBe(baseline.cost);
      expect(fin.rev).toBe(baseline.rev);
    }
  });
});

describe('resolveHoursPerMonth', () => {
  it('falls back to 160 when missing', () => {
    expect(resolveHoursPerMonth(null)).toBe(160);
    expect(resolveHoursPerMonth(undefined)).toBe(160);
  });
  it('accepts draft values', () => {
    expect(resolveHoursPerMonth(168)).toBe(168);
  });
});