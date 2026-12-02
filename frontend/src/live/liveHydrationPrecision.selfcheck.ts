/**
 * Hydration preserves calculation precision — run: npx tsx src/live/liveHydrationPrecision.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { mapResourceRow } from './liveMappers';
import type { ApiResource } from './apiTypes';
import { calcRow } from '../domain/calc';
import { displayCount } from './liveDisplay';

const api: ApiResource = {
  draft_resource_id: '11111111-1111-4111-8111-111111111111',
  draft_id: '22222222-2222-4222-8222-222222222222',
  delivery_side: 'Onshore',
  category_snapshot: 'BI',
  role_ref: 'Analyst',
  experience_snapshot: '3-5 yrs',
  people: '4.6',
  months: '6.2',
  billability_pct: '0.8',
  unused_capacity_covered: true,
  effective_cost_rate: '55.75',
  effective_price_rate: '105.25',
  original_cost_rate: null,
  original_price_rate: null,
  rate_currency: 'USD',
  location_type: null,
  notes: null,
  rate_source_ref: null,
};

const row = mapResourceRow(api);
assert.equal(row.ppl, '4.6');
assert.equal(row.mo, '6.2');
assert.equal(row.rateSnapshot?.cost, 55.75);
assert.equal(row.rateSnapshot?.price, 105.25);
assert.equal(displayCount(row.ppl, 'live'), '5');
assert.equal(displayCount(row.mo, 'live'), '6');

const r = calcRow('Onshore', {
  ...row,
  ppl: '1',
  mo: '1',
  bill: '100',
});
assert.equal(r.m?.cost, 55.75);
assert.equal(r.cost, 160 * 55.75);

const costOnly = calcRow('Offshore', {
  id: 'x',
  cat: 'BI',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '1',
  bill: '100',
  rateSnapshot: { cost: 37 },
});
assert.equal(costOnly.m?.v?.ctc, 37 * 1920);
assert.equal(costOnly.cost, 5920);
assert.ok(costOnly.rev == null);

console.log('liveHydrationPrecision.selfcheck: ok');