/**
 * End-to-end state machine for Additional Costs vs resource baselines (mandatory §8).
 * Run: npx tsx src/live/liveWorkspaceDomains.integration.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { captureResourceBaseline, resourceWorkSig } from './liveResourceBaseline';
import { liveResourcesDirty, liveAdditionalCostsDirty } from './liveWorkspaceDomains';
import { saveAdditionalCostsOnly } from './liveAdditionalCostsSave';
import type { ResourceRow, WorkCopy, OdcRow } from '../domain/types';

function rateRow(
  id: string,
  cost: number | null,
  price: number | null,
): ResourceRow {
  return {
    id,
    cat: 'Analytics',
    role: 'Analyst',
    exp: '3-5 yrs',
    ppl: '1',
    mo: '6',
    bill: '100',
    covered: 'No',
    notes: '',
    demoRateInputs: { cost, price },
  };
}

const baselineWork: WorkCopy = {
  on: [rateRow('on-1', 55, 105)],
  off: [rateRow('off-1', 65, 120)],
  bench: 0,
  odc: [{ item: 'Travel', quantity: '0', unitCost: '0', months: '0', notes: '', costTypeId: 'a' }],
  legacyODC: false,
  legacyAdditionalCost: 0,
};

const persistedSig = captureResourceBaseline(baselineWork);
assert.equal(liveResourcesDirty(baselineWork, persistedSig), false);

const edited: WorkCopy = {
  ...baselineWork,
  on: [rateRow('on-1', 99, 199)],
  off: [rateRow('off-1', 88, 188)],
};

assert.equal(liveResourcesDirty(edited, persistedSig), true);

const staged: OdcRow[] = [
  { item: 'Travel', quantity: '10', unitCost: '50', months: '1', notes: '', costTypeId: 'b' },
];
assert.equal(liveAdditionalCostsDirty(edited, staged), true);

// Simulate Additional Costs Save handler merge — preserves resource rows, updates odc only
const apiLog: string[] = [];
const CASE = '11111111-1111-4111-8111-111111111111';
await saveAdditionalCostsOnly(
  {
    putAdditionalCosts: async () => {
      apiLog.push('PUT');
      return { draft_id: CASE, current_revision: 'c'.repeat(64), saved_cost_types: [] };
    },
    fetchAdditionalCosts: async () => {
      apiLog.push('GET');
      return [];
    },
  },
  CASE,
  'd'.repeat(64),
  staged,
);

const nextWork: WorkCopy = {
  ...edited,
  on: edited.on,
  off: edited.off,
  odc: staged,
};
assert.equal(resourceWorkSig(edited), resourceWorkSig(nextWork));
assert.equal(liveResourcesDirty(nextWork, persistedSig), true, 'resource baseline unchanged after ODC save');
assert.equal(liveAdditionalCostsDirty(nextWork, null), false, 'ODC committed matches staged');

assert.deepEqual(apiLog, ['PUT', 'GET']);
assert.equal(apiLog.some((x) => x.includes('PATCH')), false);

// Reload baseline from server would reset edit overlay while odc stays committed
const reloaded: WorkCopy = {
  ...baselineWork,
  odc: staged,
};
assert.equal(liveResourcesDirty(reloaded, persistedSig), false);
assert.equal(reloaded.on[0].demoRateInputs?.cost, 55);

console.log('liveWorkspaceDomains.integration.selfcheck: ok (browser/SQL not run)');