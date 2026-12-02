/** Hourly-rate input buffer — run: npx tsx src/live/liveRateInput.selfcheck.ts */
import assert from 'node:assert/strict';
import { calcRow } from '../domain/calc';
import { applyDemoRateFieldChange, rateInputDisplayValue } from './liveRateInput';
import type { ResourceRow } from '../domain/types';

const base: ResourceRow = {
  id: '1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: 1,
  mo: 6,
  bill: 100,
  rateSnapshot: { cost: 55, price: 105 },
};

let row = applyDemoRateFieldChange(base, 'cost', '', 'live');
assert.equal(rateInputDisplayValue('Onshore', row, 'c1', {}), '', 'empty buffer after clear');
assert.equal(row.demoRateInputs?.cost, null);
assert.equal(row.rateSnapshot?.cost, undefined);

row = applyDemoRateFieldChange(row, 'cost', '120', 'live');
assert.equal(rateInputDisplayValue('Onshore', row, 'c1', {}), '120');
assert.equal(row.demoRateInputs?.cost, 120);
assert.equal(row.rateSnapshot?.price, 105, 'price snapshot preserved');
const bumped = calcRow('Onshore', row, {});
assert.equal(bumped.m?.cost, 120);
assert.equal(bumped.m?.v?.ctc, 120 * 1920);
const priceOnly = calcRow('Onshore', { ...base, rateSnapshot: { price: 105 } }, {});
assert.equal(bumped.rev, priceOnly.rev);

row = applyDemoRateFieldChange(base, 'price', '', 'live');
assert.equal(rateInputDisplayValue('Onshore', row, 'rph', {}), '');

console.log('liveRateInput.selfcheck: ok');