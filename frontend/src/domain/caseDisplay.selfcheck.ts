/**
 * Offline display Case ID checks — run: npx tsx src/domain/caseDisplay.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { casePrimaryKey, caseUserLabel } from './caseDisplay';

const uuid = 'fe1b7ef1-d27e-5274-bb85-1c28481e6239';

assert.equal(casePrimaryKey({ id: uuid }), uuid);
assert.equal(caseUserLabel({ id: uuid, displayId: 'PT-0001' }, 'live'), 'PT-0001');
assert.equal(caseUserLabel({ id: 'PC-102', displayId: undefined }, 'preview'), 'PC-102');
assert.equal(caseUserLabel({ id: uuid, displayId: undefined }, 'live'), '—');

const labels = new Set(
  Array.from({ length: 15 }, (_, i) => caseUserLabel({ id: `uuid-${i}`, displayId: `PT-${String(i + 1).padStart(4, '0')}` }, 'live')),
);
assert.equal(labels.size, 15);

console.log('caseDisplay.selfcheck: ok');