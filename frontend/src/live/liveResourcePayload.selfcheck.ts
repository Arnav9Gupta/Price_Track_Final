/**
 * Offline payload/validation checks — run: npx tsx src/live/liveResourcePayload.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  isPersistedResourceId,
  rowToCreatePayload,
  validateResourceRow,
} from './liveResourcePayload';
import type { ResourceRow } from '../domain/types';
import { LiveApiError, liveApiErrorMessage } from '../services/liveApiAdapter';

const sample: ResourceRow = {
  id: 'local-1',
  cat: 'BI',
  role: 'Senior Analyst',
  exp: '3-5 yrs',
  ppl: '2',
  mo: '6',
  bill: '80',
  covered: 'No',
  notes: '',
};

assert.equal(validateResourceRow(sample, 'Onshore'), null);
const body = rowToCreatePayload(sample, 'Onshore');
assert.equal(body.delivery_side, 'Onshore');
assert.equal(body.category_snapshot, 'BI');
assert.equal(body.role_ref, 'Senior Analyst');
assert.equal(body.experience_snapshot, '3-5 yrs');
assert.equal(body.billability_pct, '0.8');
assert.equal(body.unused_capacity_covered, false);

const fullBill = { ...sample, bill: '100', covered: '' };
assert.equal(validateResourceRow(fullBill, 'Onshore'), null);
const fullBody = rowToCreatePayload(fullBill, 'Onshore');
assert.equal(fullBody.unused_capacity_covered, true);

assert.equal(validateResourceRow({ ...sample, cat: '' }, 'Onshore')?.includes('Category'), true);
assert.equal(validateResourceRow({ ...sample, role: 'Architect' }, 'Onshore')?.includes('Role'), true);

assert.equal(isPersistedResourceId('11111111-1111-4111-8111-111111111111'), true);
assert.equal(isPersistedResourceId('local-1'), false);

assert.equal(liveApiErrorMessage(new LiveApiError(403, 'denied')), 'Resource access denied');
assert.equal(liveApiErrorMessage(new LiveApiError(409, 'stale')), 'stale');

const costOnly: ResourceRow = {
  ...sample,
  rateSnapshot: { cost: 37.25 },
  demoRateInputs: { cost: 37.25, price: null },
};
const costBody = rowToCreatePayload(costOnly, 'Offshore');
assert.equal(costBody.effective_cost_rate, '37.25');
assert.equal(costBody.effective_price_rate, undefined);
assert.equal(costBody.rate_currency, 'USD');

const priceOnly: ResourceRow = {
  ...sample,
  rateSnapshot: { price: 83.5 },
};
const priceBody = rowToCreatePayload(priceOnly, 'Onshore');
assert.equal(priceBody.effective_price_rate, '83.5');
assert.equal(priceBody.effective_cost_rate, undefined);
assert.equal(priceBody.rate_currency, 'USD');

const eurRow: ResourceRow = {
  ...costOnly,
  rateCurrency: 'EUR',
  rateSnapshot: { cost: 40, price: 80 },
};
assert.equal(rowToCreatePayload(eurRow, 'Offshore').rate_currency, 'EUR');

console.log('liveResourcePayload.selfcheck: ok');