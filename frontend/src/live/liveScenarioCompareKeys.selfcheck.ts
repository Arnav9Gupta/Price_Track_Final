/**
 * Run: npx tsx src/live/liveScenarioCompareKeys.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { compareSelectorToApi } from './liveScenarioMappers';
import {
  normalizeScenarioCompareSelection,
  scenarioCompareOptionValue,
  validScenarioCompareKeys,
} from './liveScenarioCompareKeys';
import type { ApiScenarioHeader } from './apiTypes';
import type { Version } from '../domain/types';

const id1 = '11111111-1111-4111-8111-111111111111';
const id2 = '22222222-2222-4222-8222-222222222222';
const headers: ApiScenarioHeader[] = [
  { scenario_id: id1, scenario_kind: 'Saved', scenario_name: 'Scenario 1', created_by: 'u', created_at: '' },
  { scenario_id: id2, scenario_kind: 'Saved', scenario_name: 'Scenario 3', created_by: 'u', created_at: '' },
];

assert.equal(compareSelectorToApi(id2, headers, {}), id2);
assert.equal(compareSelectorToApi('s3', headers, {}), id2);
assert.equal(compareSelectorToApi('s1', headers, {}), id1);
assert.equal(compareSelectorToApi('s2', headers, {}), null);

const v = {
  n: 1,
  scenarios: [
    { scenarioId: 1, apiScenarioId: id1, scenarioName: 'Scenario 1', revision: 'r', result: {} },
    { scenarioId: 3, apiScenarioId: id2, scenarioName: 'Scenario 3', revision: 'r', result: {} },
  ],
} as unknown as Version;

assert.equal(scenarioCompareOptionValue(v.scenarios![0]), id1);
const valid = validScenarioCompareKeys(v, false);
assert.ok(valid.has(id1));
assert.ok(valid.has('s3'));

const normalized = normalizeScenarioCompareSelection(
  { caseId: 'c', version: 1, from: 's2', to: id2 },
  v,
  false,
);
assert.equal(normalized.from, 'current');
assert.equal(normalized.to, id2);

console.log('liveScenarioCompareKeys.selfcheck: ok');