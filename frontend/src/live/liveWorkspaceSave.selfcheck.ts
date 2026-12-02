/** Offline — run: npx tsx src/live/liveWorkspaceSave.selfcheck.ts */
import assert from 'node:assert/strict';
import { liveWorkspaceSaveBlockedReason } from './liveWorkspaceSave';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';
import type { OdcRow } from '../domain/types';

assert.equal(liveWorkspaceSaveBlockedReason('Editable'), null);
assert.equal(liveWorkspaceSaveBlockedReason('Locked', { permitted: true }), null);
assert.match(
  liveWorkspaceSaveBlockedReason('Locked', { permitted: false, blockReason: 'pending approval' }) ?? '',
  /pending approval/i,
);
assert.match(liveWorkspaceSaveBlockedReason('Archived') ?? '', /not permitted/i);

const row: OdcRow = {
  item: 'Test',
  quantity: '5',
  unitCost: '10',
  months: '2',
  notes: '',
  costTypeId: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
};
const { costs, error } = validateAndBuildAdditionalCosts([row]);
assert.equal(error, null);
assert.equal(costs.length, 1);

console.log('liveWorkspaceSave.selfcheck: ok');