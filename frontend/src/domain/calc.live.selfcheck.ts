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

const noCov = calcRow('Onshore', row);
assert.equal(noCov.err, undefined, 'live SQL row should calculate without prototype category');
assert.ok(noCov.rev != null && noCov.rev > 0);

const yesCov = calcRow('Onshore', { ...row, covered: 'Yes' });
assert.ok(yesCov.cost != null && noCov.cost != null && yesCov.cost > noCov.cost!, 'covered Yes bills available hours');

const y = calcRow('Onshore', legacyCat);
assert.equal(y.err, undefined, 'legacy category must not block when effective rates are saved');

const noRate: ResourceRow = { ...row, rateSnapshot: undefined };
assert.equal(calcRow('Onshore', noRate).cost, undefined);

console.log('calc.live.selfcheck: ok');