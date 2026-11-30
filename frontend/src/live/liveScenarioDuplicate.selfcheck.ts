/**
 * Run: npx tsx src/live/liveScenarioDuplicate.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { LiveApiError } from '../services/liveApiAdapter';
import {
  duplicateScenarioUserMessage,
  parseDuplicateScenarioConflict,
  resolveScenarioDisplayName,
} from './liveScenarioDuplicate';
import type { ApiScenarioHeader } from './apiTypes';

const scenario2 = 'dc02af4e-2efc-447e-967b-27bbccd324d9';
const err = new LiveApiError(
  409,
  JSON.stringify({ code: 'DUPLICATE_SCENARIO_INPUTS', scenario_id: scenario2 }),
  { code: 'DUPLICATE_SCENARIO_INPUTS', scenario_id: scenario2 },
);
const conflict = parseDuplicateScenarioConflict(err);
assert.ok(conflict);
assert.equal(conflict!.scenario_id.toLowerCase(), scenario2);

const headers: ApiScenarioHeader[] = [
  {
    scenario_id: scenario2,
    case_id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
    draft_id: '00000000-0000-4000-8000-000000000002',
    scenario_name: 'Scenario 2',
    scenario_kind: 'Saved',
    input_fingerprint: 'x',
    created_by: '00000000-0000-4000-8000-000000000003',
    created_at: '2026-01-01',
    deleted_at: null,
    captured_draft_revision: 'f'.repeat(64),
    snapshot_contract_version: 1,
  },
];

assert.equal(resolveScenarioDisplayName(scenario2, headers, undefined), 'Scenario 2');
const msg = duplicateScenarioUserMessage(conflict!, headers, undefined);
assert.match(msg, /Scenario 2/);
assert.match(msg, /already exists/);

assert.equal(parseDuplicateScenarioConflict(new LiveApiError(409, 'Working Draft changed')), null);

console.log('liveScenarioDuplicate.selfcheck: ok');