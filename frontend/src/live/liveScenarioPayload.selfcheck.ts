/**
 * Offline scenario override checks — run: npx tsx src/live/liveScenarioPayload.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { buildResourceOverrides } from './liveScenarioPayload';
import type { ResourceRow, WorkCopy } from '../domain/types';
import { compareSelectorToApi } from './liveScenarioMappers';
import type { ApiScenarioHeader } from './apiTypes';

const id = '11111111-1111-4111-8111-111111111111';
const row = (p: Partial<ResourceRow>): ResourceRow => ({
  id,
  cat: '',
  role: 'Role A',
  exp: '3–5 yrs',
  ppl: '2',
  mo: '6',
  bill: '80',
  covered: 'No',
  notes: '',
  ...p,
});

const committed: WorkCopy = { on: [row({})], off: [], bench: 5, odc: [], legacyODC: false, legacyAdditionalCost: 0 };
const staging: WorkCopy = { ...committed, on: [row({ ppl: '3' })] };
const overrides = buildResourceOverrides(committed, staging);
assert.equal(overrides[id]?.people, '3');

const rateCommitted: WorkCopy = {
  ...committed,
  on: [row({ rateSnapshot: { cost: 50, price: 100 } })],
};
const rateStaging: WorkCopy = {
  ...rateCommitted,
  on: [row({ rateSnapshot: { cost: 55, price: 100 } })],
};
const rateOverrides = buildResourceOverrides(rateCommitted, rateStaging);
assert.equal(rateOverrides[id]?.effective_cost_rate, '55');

const demoStaging: WorkCopy = {
  ...committed,
  on: [row({ demoRateInputs: { cost: 60, price: 100 } })],
};
const demoOverrides = buildResourceOverrides(committed, demoStaging);
assert.equal(demoOverrides[id]?.effective_cost_rate, '60');

const headersWithBase: ApiScenarioHeader[] = [
  {
    scenario_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    case_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
    draft_id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    scenario_name: 'Base Scenario',
    scenario_kind: 'Base',
    input_fingerprint: 'x',
    created_by: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
    created_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    captured_draft_revision: null,
    snapshot_contract_version: 1,
  },
];
assert.equal(compareSelectorToApi('base', headersWithBase, {}), 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');
assert.equal(compareSelectorToApi('current', headersWithBase, {}), 'current');

const historicalHeaders: ApiScenarioHeader[] = [
  {
    scenario_id: 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
    case_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
    draft_id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    scenario_name: 'Scenario 1',
    scenario_kind: 'Saved',
    input_fingerprint: 'x',
    created_by: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
    created_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    captured_draft_revision: 'f'.repeat(64),
    snapshot_contract_version: 1,
  },
];
assert.equal(compareSelectorToApi('base', historicalHeaders, {}), null);

console.log('liveScenarioPayload.selfcheck: ok');