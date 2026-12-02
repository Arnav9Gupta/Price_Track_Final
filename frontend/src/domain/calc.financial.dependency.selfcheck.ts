/**
 * Live financial dependency checks — run: npx tsx src/domain/calc.financial.dependency.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { ANNUAL_HOURS } from './constants';
import { calcRow, totals } from './calc';

const base = {
  id: 'r1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '2',
  bill: '80',
  covered: 'Yes' as const,
  rateSnapshot: { cost: 30, price: 50 },
};

function row(over: Partial<typeof base> = {}) {
  return { ...base, ...over };
}

// Cost change
{
  const a = calcRow('Onshore', row());
  const b = calcRow('Onshore', row({ rateSnapshot: { cost: 40, price: 50 } }));
  assert.notEqual(a.m?.v?.ctc, b.m?.v?.ctc);
  assert.equal(b.m?.v?.ctc, 40 * ANNUAL_HOURS);
  assert.notEqual(a.cost, b.cost);
  assert.equal(a.rev, b.rev);
  assert.notEqual(a.unusedCost, b.unusedCost);
}

// Price change
{
  const a = calcRow('Onshore', row());
  const b = calcRow('Onshore', row({ rateSnapshot: { cost: 30, price: 60 } }));
  assert.equal(a.m?.v?.ctc, b.m?.v?.ctc);
  assert.equal(a.cost, b.cost);
  assert.notEqual(a.rev, b.rev);
}

// Unused capacity toggle — row cost/revenue/CTC unchanged
{
  const yes = calcRow('Onshore', row({ covered: 'Yes' }));
  const no = calcRow('Onshore', row({ covered: 'No' }));
  assert.equal(yes.cost, no.cost);
  assert.equal(yes.rev, no.rev);
  assert.equal(yes.m?.v?.ctc, no.m?.v?.ctc);
  assert.notEqual(yes.unusedCost, no.unusedCost);
  const tYes = totals([row({ covered: 'Yes' })], [], 5);
  const tNo = totals([row({ covered: 'No' })], [], 5);
  assert.notEqual(tYes.bench, tNo.bench);
  assert.equal(tYes.rev, tNo.rev);
  assert.equal(tYes.on.cm, tNo.on.cm);
}

// Bench = base + chargeable once
{
  const t = totals([row()], [], 5);
  assert.equal(t.bench, (t.benchBase ?? 0) + (t.chargeableUnused ?? 0));
}

console.log('calc.financial.dependency.selfcheck: ok');