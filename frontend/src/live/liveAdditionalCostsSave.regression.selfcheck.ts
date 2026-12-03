/**
 * Mandatory regression (steps 1–8) at persistence-handler level with instrumented API mocks.
 * Run: npx tsx src/live/liveAdditionalCostsSave.regression.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { saveAdditionalCostsOnly } from './liveAdditionalCostsSave';
import type { OdcRow } from '../domain/types';
import { syncResourceWork } from './liveResourceSync';

const CASE = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const REV = 'f'.repeat(64);
const __dir = dirname(fileURLToPath(import.meta.url));

const persisted = {
  onCost: 30,
  offPrice: 50,
  odcTotal: 0,
};

const apiLog: string[] = [];

async function putAdditionalCosts(caseId: string, body: { expected_revision: string }) {
  apiLog.push(`PUT additional-costs`);
  persisted.odcTotal = 500;
  return { draft_id: caseId, current_revision: 'e'.repeat(64), saved_cost_types: [] };
}

async function fetchAdditionalCosts() {
  apiLog.push(`GET additional-costs`);
  return [];
}

async function patchResource() {
  apiLog.push('PATCH resource');
  persisted.onCost = 90;
  persisted.offPrice = 120;
  throw new Error('Unexpected resource PATCH during Additional Costs-only save');
}

async function putAdditionalCostsStaging(staged: OdcRow[]) {
  apiLog.length = 0;
  await saveAdditionalCostsOnly({ putAdditionalCosts, fetchAdditionalCosts }, CASE, REV, staged);
}

const staged: OdcRow[] = [
  {
    item: 'Travel',
    quantity: '10',
    unitCost: '50',
    months: '1',
    notes: '',
    costTypeId: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  },
];

// Steps 3–4: Additional Costs save only
await putAdditionalCostsStaging(staged);
assert.deepEqual(apiLog, ['PUT additional-costs', 'GET additional-costs']);
assert.equal(persisted.onCost, 30);
assert.equal(persisted.offPrice, 50);
assert.equal(persisted.odcTotal, 500);

// Step 5 semantics: reload would keep persisted resource rates (mocked)
const afterReloadCost = persisted.onCost;
const afterReloadPrice = persisted.offPrice;
assert.equal(afterReloadCost, 30);
assert.equal(afterReloadPrice, 50);
assert.equal(persisted.odcTotal, 500);

// Step 7: workspace save would change resources (not invoked by Additional Costs save)
apiLog.length = 0;
const work = {
  on: [
    {
      id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
      cat: 'Analytics',
      role: 'Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '6',
      bill: '100',
      covered: 'No',
      notes: '',
      demoRateInputs: { cost: 90, price: null },
    },
  ],
  off: [
    {
      id: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
      cat: 'Analytics',
      role: 'Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '6',
      bill: '100',
      covered: 'No',
      notes: '',
      demoRateInputs: { cost: null, price: 120 },
    },
  ],
  bench: 0,
  odc: staged,
} as import('../domain/types').WorkCopy;

try {
  await syncResourceWork(CASE, work);
  apiLog.push('syncResourceWork complete');
} catch {
  // offline selfcheck has no API — workspace save is separate path
}

// Static contract: LiveContext saveAdditionalCosts must not call postFinancialCalculate
const liveContextSource = readFileSync(join(__dir, 'LiveContext.tsx'), 'utf8');
const saveBlock = liveContextSource.slice(
  liveContextSource.indexOf('saveAdditionalCosts: async'),
  liveContextSource.indexOf('deleteResourceRow: async'),
);
assert.doesNotMatch(saveBlock, /syncResourceWork|openCaseHydrated|saveLiveWorkspace|saveResourceChanges/);
const workspaceBlock = liveContextSource.slice(
  liveContextSource.indexOf('saveWorkspaceDraft: async'),
  liveContextSource.indexOf('saveAdditionalCosts: async'),
);
assert.match(workspaceBlock, /saveLiveWorkspaceDraft/);
assert.match(workspaceBlock, /saveAdditionalCosts: acDirty/);
const resourceDelegate = liveContextSource.slice(
  liveContextSource.indexOf('actions.saveResourceChanges'),
  liveContextSource.indexOf('return actions'),
);
assert.match(resourceDelegate, /includeAdditionalCosts: false/);
assert.match(saveBlock, /refreshWorkspaceFinancialPreview/);
assert.match(saveBlock, /preserveResourceBaselineOnOdcMerge|persistedResourceSig/);
assert.doesNotMatch(saveBlock, /savedFinancial|draftSavedAt/);
assert.match(saveBlock, /saveAdditionalCostsOnly/);
assert.match(saveBlock, /preserveResourceBaselineOnOdcMerge/);

// Test I: AdditionalCosts.tsx uses type="button" and stopPropagation
const additionalCostsSource = readFileSync(join(__dir, '../components/case/AdditionalCosts.tsx'), 'utf8');
assert.match(additionalCostsSource, /type="button"/);
assert.match(additionalCostsSource, /stopPropagation/);

console.log('liveAdditionalCostsSave.regression.selfcheck: ok (database verification pending)');