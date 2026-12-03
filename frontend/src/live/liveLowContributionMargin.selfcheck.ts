/** Acceptance tests 1–2, 9 — Overall CM threshold and dynamic warning helpers. */
import assert from 'node:assert/strict';
import { calcRow, totals } from '../domain/calc';
import {
  LOW_OVERALL_CM_WARNING,
  OVERALL_CM_WARNING_THRESHOLD,
  overallCmLowWarning,
} from './liveLowContributionMargin';

const row = {
  id: '1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '6',
  bill: '100',
  covered: 'No',
  rateSnapshot: { cost: 30, price: 50 },
};

// Test 1 — threshold boundaries
assert.equal(overallCmLowWarning(0.1001), false, '10.01% — no warning');
assert.equal(overallCmLowWarning(0.1), true, '10% — warning');
assert.equal(overallCmLowWarning(0.0999), true, '9.99% — warning');
assert.equal(overallCmLowWarning(0), true, '0% — warning');
assert.equal(overallCmLowWarning(-0.05), true, 'negative — warning');
assert.equal(overallCmLowWarning(null), false, 'unavailable — no warning');

assert.equal(OVERALL_CM_WARNING_THRESHOLD, 0.1);
assert.match(LOW_OVERALL_CM_WARNING, /upon successful submission/);

// Test 2 — dynamic crossing via Cost $/hr / Price $/hr
{
  const loose = totals([{ ...row, rateSnapshot: { cost: 30, price: 50 } }], [], 0);
  const tight = totals([{ ...row, rateSnapshot: { cost: 47, price: 50 } }], [], 0);
  assert.ok(loose.cm != null && tight.cm != null);
  assert.equal(overallCmLowWarning(loose.cm), false);
  assert.equal(overallCmLowWarning(tight.cm), true);
}

// Test 9 — obsolete fixed-overhead flag removed from calc rows
{
  const x = calcRow('Onshore', row);
  assert.equal('fixedOverheadWarning' in x, false);
  const sunk = calcRow('Onshore', {
    ...row,
    originalSavedCost: 100,
    demoRateInputs: { cost: 40 },
    demoRateOverride: true,
  });
  assert.equal('fixedOverheadWarning' in sunk, false);
}

console.log('liveLowContributionMargin.selfcheck: ok');