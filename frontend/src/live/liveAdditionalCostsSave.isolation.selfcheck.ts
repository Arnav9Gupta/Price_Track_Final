/** Regression — run: npx tsx src/live/liveAdditionalCostsSave.isolation.selfcheck.ts */
import assert from 'node:assert/strict';
import { saveAdditionalCostsOnly } from './liveAdditionalCostsSave';
import { formatLiveSavedCalculation, savedCalculationUsesBlockers } from './liveSavedCalculation';
import type { OdcRow } from '../domain/types';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';

const CASE = '11111111-1111-4111-8111-111111111111';
const REV = 'a'.repeat(64);

const calls: { method: string; path: string }[] = [];

const putAdditionalCosts = async (caseId: string, body: unknown) => {
  calls.push({ method: 'PUT', path: `/pricing-cases/${caseId}/draft/additional-costs` });
  assert.equal(caseId, CASE);
  assert.ok(body && typeof body === 'object');
  return { draft_id: CASE, current_revision: 'b'.repeat(64), saved_cost_types: [] };
};

const fetchAdditionalCosts = async (caseId: string) => {
  calls.push({ method: 'GET', path: `/pricing-cases/${caseId}/draft/additional-costs` });
  return [];
};

const stagedRow: OdcRow = {
  item: 'PT5B_1',
  quantity: '10',
  unitCost: '50',
  months: '1',
  notes: '',
  costTypeId: '22222222-2222-4222-8222-222222222222',
};

// Mandatory regression scenario steps 1–4 (API layer)
calls.length = 0;
await saveAdditionalCostsOnly({ putAdditionalCosts, fetchAdditionalCosts }, CASE, REV, [stagedRow]);
const writeMethods = calls.filter((c) => c.method !== 'GET');
assert.deepEqual(
  writeMethods,
  [{ method: 'PUT', path: `/pricing-cases/${CASE}/draft/additional-costs` }],
  'Test J — only Additional Costs PUT',
);
assert.equal(calls.some((c) => c.path.includes('/draft/resources')), false);
assert.equal(calls.some((c) => c.path.includes('financial-calculate')), false);
assert.equal(calls.some((c) => c.path.includes('/draft/save')), false);
assert.equal(calls.some((c) => c.path.includes('/draft/reopen')), false);

// Test A — predefined unchanged (builder accepts rows)
assert.equal(validateAndBuildAdditionalCosts([{ ...stagedRow, quantity: '0', unitCost: '0', months: '0' }]).error, null);

// Test C — explicit zeros
assert.equal(
  validateAndBuildAdditionalCosts([{ ...stagedRow, quantity: '0', unitCost: '0', months: '0' }]).costs.length,
  1,
);

// Test B — incomplete staged Additional Costs blocked before any network I/O
assert.match(
  validateAndBuildAdditionalCosts([{ ...stagedRow, quantity: '', unitCost: '10', months: '1' }]).error ?? '',
  /quantity|complete|required/i,
);

// Test D — repeated save idempotent at client (two PUTs allowed)
calls.length = 0;
await saveAdditionalCostsOnly({ putAdditionalCosts, fetchAdditionalCosts }, CASE, REV, [stagedRow]);
await saveAdditionalCostsOnly({ putAdditionalCosts, fetchAdditionalCosts }, CASE, REV, [stagedRow]);
assert.equal(calls.filter((c) => c.method === 'PUT').length, 2);

// Test E & G — Saved Calculation format
const line = formatLiveSavedCalculation(
  { provisional_total_revenue: 686545.2, provisional_overall_cm_pct: 0.5 },
  '2025-11-17T13:30:00.000Z',
);
assert.match(line, /Revenue \$686,545/);
assert.match(line, /CM 50%/);
assert.match(line, /saved 17 Nov/);
assert.equal(formatLiveSavedCalculation(null, null), 'No saved calculation yet.');
assert.equal(savedCalculationUsesBlockers('Backend blocked: FIN-06'), true);

console.log('liveAdditionalCostsSave.isolation.selfcheck: ok');