/**
 * Run: npx tsx src/live/liveScenarioNaming.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { displayScenarioLabel, nextScenarioName, parseScenarioDisplayNumber } from './liveScenarioNaming';
import type { ApiScenarioHeader } from './apiTypes';

assert.equal(parseScenarioDisplayNumber('Scenario 2', 9), 2);
assert.equal(displayScenarioLabel('Scenario 3', 1), 'Scenario 3');

const headers = [
  { scenario_name: 'Scenario 1', scenario_kind: 'Saved' },
  { scenario_name: 'Scenario 2', scenario_kind: 'Saved' },
] as ApiScenarioHeader[];
assert.equal(nextScenarioName(headers), 'Scenario 3');

console.log('liveScenarioNaming.selfcheck: ok');