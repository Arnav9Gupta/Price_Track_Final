/** Mandatory Live financial acceptance tests (contract v2). */
import assert from 'node:assert/strict';
import { ANNUAL_HOURS, HPM } from './constants';
import { calcRow, totals } from './calc';
import { applyColaDiscount } from './financialContract';

const row = (overrides: Partial<Parameters<typeof calcRow>[1]> = {}) => ({
  id: 'r1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '2',
  bill: '100',
  covered: 'Yes',
  rateSnapshot: { cost: 30, price: 50 },
  ...overrides,
});

function sideCm(on: ReturnType<typeof calcRow>) {
  if (on.cost == null || on.rev == null || on.rev <= 0) return null;
  return (on.rev - on.cost) / on.rev;
}

// Test 1
{
  const r = calcRow('Onshore', row());
  assert.equal(r.m?.v?.ctc, 30 * ANNUAL_HOURS);
  assert.equal(r.cost, 9600);
  assert.equal(r.rev, 16000);
  assert.equal(sideCm(r), 0.4);
  assert.equal(r.unusedCost, 0);
}

// Test 2 — Cost to 40
{
  const r = calcRow('Onshore', { ...row(), rateSnapshot: { cost: 40, price: 50 } });
  assert.equal(r.m?.v?.ctc, 40 * ANNUAL_HOURS);
  assert.equal(r.cost, 12800);
  assert.equal(r.rev, 16000);
  assert.equal(sideCm(r), 0.2);
}

// Test 3 — Price to 60
{
  const r = calcRow('Onshore', { ...row(), rateSnapshot: { cost: 30, price: 60 } });
  assert.equal(r.m?.v?.ctc, 30 * ANNUAL_HOURS);
  assert.equal(r.cost, 9600);
  assert.equal(r.rev, 19200);
  assert.equal(sideCm(r), 0.5);
}

// Test 4 — partial billability
{
  const partial = row({ bill: '80', covered: 'Yes' });
  const yes = calcRow('Onshore', partial);
  const no = calcRow('Onshore', { ...partial, covered: 'No' });
  assert.equal(yes.cost, 7680);
  assert.equal(yes.rev, 12800);
  assert.equal(sideCm(yes), 0.4);
  assert.equal(yes.unusedCost, 1920);
  assert.equal(no.unusedCost, 0);
  assert.equal(no.cost, yes.cost);
  assert.equal(no.rev, yes.rev);
}

// Test 5 — overall with bench + ODC
{
  const t = totals(
    [row({ bill: '80', covered: 'Yes', rateSnapshot: { cost: 30, price: 50 } })],
    [],
    5,
    undefined,
    true,
    500,
    undefined,
  );
  const benchBase = 7680 * 0.05;
  assert.equal(t.chargeableUnused, 1920);
  assert.equal(t.benchBase, benchBase);
  assert.equal(t.bench, benchBase + 1920);
  assert.equal(t.cost, 10484);
  assert.equal(t.rev, 12800);
  const cm = (12800 - 10484) / 12800;
  assert.ok(Math.abs((t.cm ?? 0) - cm) < 1e-9);
  assert.ok(Math.abs(cm - 0.1809375) < 1e-9);
}

// Test 6 — switch to No
{
  const t = totals(
    [row({ bill: '80', covered: 'No', rateSnapshot: { cost: 30, price: 50 } })],
    [],
    5,
    undefined,
    true,
    500,
    undefined,
  );
  assert.equal(t.chargeableUnused, 0);
  assert.equal(t.bench, 384);
  assert.equal(t.cost, 8564);
  const cm = (12800 - 8564) / 12800;
  assert.ok(Math.abs(cm - 0.3309375) < 1e-9);
}

// Test 7 — display vs calculation precision
{
  const r = calcRow('Onshore', row({ rateSnapshot: { cost: 30.7, price: 50.3 } }));
  assert.equal(r.m?.v?.ctc, Math.round(30.7 * ANNUAL_HOURS));
  assert.equal(r.cost, 320 * 30.7);
}

// Partial effective cost only — CTC and cost without price
{
  const partial = row({ rateSnapshot: { cost: 30 }, bill: '100' });
  const r = calcRow('Onshore', partial);
  assert.equal(r.m?.v?.ctc, 57600);
  assert.equal(r.cost, 9600);
  assert.equal(r.rev, undefined);
}

// Test 4 — manual rates without master (both sides)
{
  const manual = {
    id: 'm1',
    cat: '',
    role: '',
    exp: '',
    ppl: '1',
    mo: '1',
    bill: '100',
    covered: 'Yes' as const,
    demoRateOverride: true,
    demoRateInputs: { cost: 37, price: 83 },
  };
  for (const side of ['Onshore', 'Offshore'] as const) {
    const r = calcRow(side, manual);
    assert.equal(r.m?.v?.ctc, 71040);
    assert.equal(r.cost, 5920);
    assert.equal(r.rev, 13280);
    assert.notEqual(r.err, 'select');
  }
}

// Test 8 — parity Onshore vs Offshore
{
  const inp = row({ bill: '80', covered: 'Yes', rateSnapshot: { cost: 30, price: 50 } });
  const on = calcRow('Onshore', inp);
  const off = calcRow('Offshore', inp);
  assert.deepEqual({ cost: on.cost, rev: on.rev, u: on.unusedCost }, { cost: off.cost, rev: off.rev, u: off.unusedCost });
}

assert.equal(HPM, 160);
assert.equal(ANNUAL_HOURS, 1920);
assert.equal(applyColaDiscount(100_000, 0.07, 0.05), 101_650);

console.log('calc.contract.selfcheck: ok');