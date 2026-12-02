import assert from 'node:assert/strict';
import { calcRow, resolveReferenceCost } from './calc';
import { ANNUAL_HOURS } from './constants';
import type { ResourceRow } from './types';

const row: ResourceRow = {
  id: 't1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3–5 yrs',
  ppl: '1',
  mo: '1',
  bill: '100',
  rateSnapshot: { cost: 99, price: 120 },
  demoRateOverride: true,
  demoRateInputs: { cost: 77, price: 120 },
};

const ref0 = resolveReferenceCost('Onshore', row.cat, row.role, row.exp);
assert.ok(ref0);
assert.equal(ref0.annualCtc, Math.round(ref0.refCostPerHour * ANNUAL_HOURS));

const x = calcRow('Onshore', row);
assert.equal(x.m?.v?.ctc, Math.round(77 * ANNUAL_HOURS));
assert.notEqual(x.m?.cost, ref0.refCostPerHour);

row.demoRateInputs = { cost: 77, price: 150 };
const x2 = calcRow('Onshore', row);
assert.equal(x2.m?.v?.ctc, Math.round(77 * ANNUAL_HOURS));
assert.equal(x2.rev, 160 * 150);

row.exp = '6–9 yrs';
const ref1 = resolveReferenceCost('Onshore', row.cat, row.role, row.exp);
const x3 = calcRow('Onshore', row);
assert.notEqual(ref1!.annualCtc, ref0.annualCtc);
assert.equal(x3.m?.v?.ctc, Math.round(77 * ANNUAL_HOURS));

console.log('calc.reference.selfcheck ok');