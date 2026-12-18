/**
 * Offline staging scenario body — run: npx tsx src/live/liveScenarioStagingCreate.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { buildStagingScenarioCreateBody } from './liveScenarioStagingCreate';
import type { ResourceRow, WorkCopy } from '../domain/types';

const rev = 'a'.repeat(64);
const id = '11111111-1111-4111-8111-111111111111';
const row = (p: Partial<ResourceRow>): ResourceRow => ({
  id,
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '2',
  mo: '6',
  bill: '80',
  covered: 'No',
  notes: '',
  rateSnapshot: { cost: 50, price: 100 },
  ...p,
});

const committed: WorkCopy = { on: [row({})], off: [], bench: 5, odc: [], legacyODC: false, legacyAdditionalCost: 0 };
const staging: WorkCopy = {
  ...committed,
  on: [row({ ppl: '3' })],
  off: [row({ id: 'new-off', cat: 'Data Engineering', role: 'Lead Analyst' })],
};

const { body, error } = buildStagingScenarioCreateBody('Scenario 9', rev, committed, staging);
assert.equal(error, null);
assert.equal(body.resources.length, 2);
assert.equal(body.resources[0].people, '3');
assert.equal(body.resources[0].source_draft_resource_id, id.toLowerCase());
assert.equal(body.resources[1].source_draft_resource_id, null);
assert.equal(body.expected_draft_revision, rev);

console.log('liveScenarioStagingCreate.selfcheck: ok');