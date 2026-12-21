import assert from 'node:assert/strict';
import { parseLiveFinancial } from './liveFinancial';

const fin = parseLiveFinancial({
  status: 'blocked',
  blockers: ['Missing effective rates for resource abc'],
  warnings: ['Provisional only'],
  provisional_total_revenue: '120000',
  provisional_total_cost: '80000',
  provisional_overall_cm_pct: '0.333333',
});

assert.ok(fin);
assert.equal(fin!.blockers.length, 1);
assert.equal(Array.isArray(fin!.quoteBlockers), true);
assert.equal(fin!.provisionalRevenue, 120000);

console.log('liveFinancial.selfcheck: ok');