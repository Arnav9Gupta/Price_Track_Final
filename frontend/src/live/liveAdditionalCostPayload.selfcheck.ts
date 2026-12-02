/**
 * Offline Additional Costs payload checks — run: npx tsx src/live/liveAdditionalCostPayload.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { additionalCostsPending } from '../domain/odc';
import { liveOdcDefaults } from './liveOdc';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';
import type { OdcRow } from '../domain/types';
import { LiveApiError, liveApiErrorMessage } from '../services/liveApiAdapter';

const row = (patch: Partial<OdcRow>): OdcRow => ({
  item: 'Leadership Oversight',
  quantity: '',
  unitCost: '',
  months: '',
  notes: '',
  costTypeId: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  ...patch,
});

const unchanged = validateAndBuildAdditionalCosts([row({ quantity: '2', unitCost: '10', months: '1' })]);
assert.equal(unchanged.costs.length, 1);
assert.equal(unchanged.costs[0]?.quantity, '2');
const allZero = validateAndBuildAdditionalCosts([
  row({ quantity: '0', unitCost: '0', months: '0' }),
]);
assert.equal(allZero.costs[0]?.quantity, '0');
const emptyCommit = validateAndBuildAdditionalCosts([row({})]);
assert.equal(emptyCommit.costs.length, 1);
assert.equal(emptyCommit.costs[0]?.quantity, '0');
assert.equal(
  validateAndBuildAdditionalCosts([row({ quantity: '2', unitCost: '100', months: '3' })]).error,
  null,
);
const built = validateAndBuildAdditionalCosts([row({ quantity: '2', unitCost: '100', months: '3' })]);
assert.equal(built.costs[0]?.quantity, '2');
assert.equal(built.costs[0]?.unit_cost, '100');
assert.equal(built.costs[0]?.months, '3');

assert.match(
  validateAndBuildAdditionalCosts([row({ quantity: '1', unitCost: '', months: '2' })]).error ?? '',
  /incomplete/i,
);

assert.equal(
  validateAndBuildAdditionalCosts([
    row({ quantity: '1', unitCost: '1', months: '1', costTypeId: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb' }),
    row({ quantity: '2', unitCost: '2', months: '2', costTypeId: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb' }),
  ]).error,
  'Duplicate Additional Cost type in save payload.',
);

assert.equal(liveApiErrorMessage(new LiveApiError(409, 'Working Draft changed')), 'Working Draft changed');

const committed = liveOdcDefaults().map((r, i) => ({ ...r, costTypeId: `id-${i}` }));
const staged = committed.map((r) => ({ ...r }));
assert.equal(additionalCostsPending(committed, staged), false);
staged[0] = { ...staged[0], quantity: '1' };
assert.equal(additionalCostsPending(committed, staged), true);
assert.equal(
  additionalCostsPending([{ ...committed[0], quantity: '2' }], [{ ...committed[0], quantity: 2 }]),
  false,
  'number vs string normalization avoids false dirty',
);

console.log('liveAdditionalCostPayload.selfcheck: ok');