import assert from 'node:assert/strict';
import { calcRow } from './calc';
import type { ResourceRow } from './types';

const row: ResourceRow = {
  id: '11111111-1111-4111-8111-111111111111',
  cat: '',
  role: 'Fictional Data Science',
  roleLabel: 'Fictional Data Science',
  exp: '3–5 yrs',
  ppl: '2',
  mo: '6',
  bill: '80',
  covered: 'No',
  rateSnapshot: { cost: 95, price: 120 },
};

const legacyCat: ResourceRow = {
  ...row,
  cat: 'Fictional Data Science',
};

const x = calcRow('Onshore', row);
assert.equal(x.err, undefined, 'live SQL row should calculate without prototype category');
assert.ok(x.rev != null && x.rev > 0);

const y = calcRow('Onshore', legacyCat);
assert.equal(y.err, undefined, 'legacy category must not block when effective rates are saved');
assert.ok(y.cost != null && y.cost > x.cost!, 'unused capacity No adds cost beyond billable hours');

const noRate: ResourceRow = { ...row, rateSnapshot: undefined };
assert.equal(calcRow('Onshore', noRate).err, 'rate');

console.log('calc.live.selfcheck: ok');