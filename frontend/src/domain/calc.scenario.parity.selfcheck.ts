/**
 * Test 8 — Current Draft vs scenario workspace parity (same calc contract).
 * Run: npx tsx src/domain/calc.scenario.parity.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { calcRow, totals } from './calc';
import { clientPreviewFromTotals } from '../live/liveFinancialMap';
import { currentDraftScenarioResult, financialToResult, workFromScenarioView } from '../live/liveScenarioMappers';
import type { ApiScenarioView } from '../live/apiTypes';

const resource = {
  id: 'r-parity',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '2',
  bill: '80',
  covered: 'Yes' as const,
  rateSnapshot: { cost: 30, price: 50 },
};

const work = {
  on: [resource],
  off: [],
  bench: 5,
  odc: undefined,
  legacyODC: false,
  legacyAdditionalCost: 0,
};

const workspace = totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost);
const preview = clientPreviewFromTotals(workspace);
const current = currentDraftScenarioResult(preview as Record<string, unknown>);

const apiView = {
  scenario_id: '00000000-0000-4000-8000-000000000099',
  revision: 'test',
  scenario_name: 'Parity',
  resources: [
    {
      delivery_side: 'Onshore',
      category_snapshot: 'Analytics',
      role_ref: 'Analyst',
      experience_snapshot: '3-5 yrs',
      people: '1',
      months: '2',
      billability_pct: '0.8',
      unused_capacity_covered: true,
      effective_cost_rate: '30',
      effective_price_rate: '50',
    },
  ],
  additional_costs: [],
  financial_preview: preview,
} as unknown as ApiScenarioView;

const scenarioWork = workFromScenarioView(apiView);
const scenarioTotals = totals(
  scenarioWork.on,
  scenarioWork.off,
  scenarioWork.bench,
  scenarioWork.odc,
  scenarioWork.legacyODC,
  scenarioWork.legacyAdditionalCost,
);
const fromScenarioPreview = financialToResult(preview);

assert.equal(workspace.cost, scenarioTotals.cost);
assert.equal(workspace.rev, scenarioTotals.rev);
assert.equal(workspace.cm, scenarioTotals.cm);
assert.equal(workspace.bench, scenarioTotals.bench);
assert.equal(current.cost, fromScenarioPreview.cost);
assert.equal(current.rev, fromScenarioPreview.rev);
assert.equal(current.cm, fromScenarioPreview.cm);

// Scenario cost vs price isolation
const costBumped = calcRow('Onshore', { ...resource, rateSnapshot: { cost: 40, price: 50 } });
assert.notEqual(costBumped.m?.v?.ctc, 30 * 1920);
assert.equal(costBumped.rev, calcRow('Onshore', resource).rev);

const priceBumped = calcRow('Onshore', { ...resource, rateSnapshot: { cost: 30, price: 60 } });
assert.equal(priceBumped.m?.v?.ctc, 30 * 1920);
assert.notEqual(priceBumped.cost, priceBumped.rev);

console.log('calc.scenario.parity.selfcheck: ok');