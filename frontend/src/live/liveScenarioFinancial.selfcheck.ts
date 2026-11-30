/**
 * Offline regression for scenario financial mapping — run:
 * npx tsx src/live/liveScenarioFinancial.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  compareSelectorToApi,
  currentDraftScenarioResult,
  financialToResult,
  formatScenarioMetric,
  scenarioViewToEntry,
} from './liveScenarioMappers';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import type { ScenarioEntry } from '../domain/types';
import { BENCH_BLOCKER, describeSnapshotFinancialUnavailable } from './liveScenarioFinancial';

const blockedView = {
  scenario_id: '00000000-0000-4000-8000-000000000001',
  revision: 'abc',
  resources: [],
  additional_costs: [],
  financial_preview: null,
  financial_blockers: ['Legacy/incomplete snapshot cannot be edited, applied or independently recalculated'],
  stale: false,
} as unknown as ApiScenarioView;

const entry = scenarioViewToEntry(blockedView, 1);
assert.equal(entry.result.cost, null);
assert.equal(formatScenarioMetric(entry, 'cost', (v) => String(v)), 'Unavailable');

const preview = {
  provisional_total_cost: '712580',
  provisional_total_revenue: '967680',
  provisional_overall_cm_pct: '0.263',
  blockers: [],
  warnings: [],
  status: 'blocked',
  case_id: '00000000-0000-4000-8000-000000000099',
  lines: [],
  regions: {},
} as const;
const fromSummary = currentDraftScenarioResult(preview as unknown as Record<string, unknown>);
const fromCompare = financialToResult(preview);
assert.equal(fromSummary.cost, 712580);
assert.equal(fromCompare.rev, 967680);
assert.notEqual(fromSummary.cost, 748100);

const headers: ApiScenarioHeader[] = [
  {
    scenario_id: '11111111-1111-4111-8111-111111111111',
    case_id: 'x',
    draft_id: 'y',
    scenario_name: 'Saved',
    scenario_kind: 'Saved',
    input_fingerprint: 'z',
    created_by: 'u',
    created_at: '2026-01-01',
    deleted_at: null,
    captured_draft_revision: 'a'.repeat(64),
    snapshot_contract_version: 1,
  },
];
assert.equal(compareSelectorToApi('current', headers, {}), 'current');
assert.equal(compareSelectorToApi('base', headers, {}), null);
assert.equal(compareSelectorToApi('s9', headers, {}), null);

const stale: ScenarioEntry = {
  ...entry,
  financialBlockers: [],
  stale: true,
  result: { cost: null, rev: null, cm: null, gm: null },
  scenarioId: 1,
  inputs: entry.inputs,
};
assert.equal(formatScenarioMetric(stale, 'rev', (v) => String(v)), 'Stale snapshot');

assert.match(describeSnapshotFinancialUnavailable([BENCH_BLOCKER]), /10\.00%/);
assert.match(describeSnapshotFinancialUnavailable([BENCH_BLOCKER]), /5%/);

console.log('liveScenarioFinancial.selfcheck: ok');