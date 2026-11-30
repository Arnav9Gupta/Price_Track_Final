/**
 * Run: npx tsx src/live/liveScenarioCompareLifecycle.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  compareRequestKey,
  compareSelectorKey,
  financialPreviewFingerprint,
  shouldSkipCompareFetch,
} from './liveScenarioCompareLifecycle';

assert.equal(compareSelectorKey('current', 'current'), 'current|current');
assert.equal(compareRequestKey('case', 'current', 's1'), 'case|current|s1');

assert.equal(
  shouldSkipCompareFetch({
    requestKey: 'a',
    selectorKey: 'current|current',
    cachedSelectorKey: 'current|current',
    inFlightKey: null,
    failedAt: undefined,
    now: 1000,
    failCooldownMs: 5000,
  }),
  true,
);

assert.equal(
  shouldSkipCompareFetch({
    requestKey: 'a',
    selectorKey: 'current|s1',
    cachedSelectorKey: 'current|current',
    inFlightKey: 'a',
    failedAt: undefined,
    now: 1000,
    failCooldownMs: 5000,
  }),
  true,
);

assert.equal(
  shouldSkipCompareFetch({
    requestKey: 'a',
    selectorKey: 'current|s1',
    cachedSelectorKey: null,
    inFlightKey: null,
    failedAt: 900,
    now: 1000,
    failCooldownMs: 5000,
  }),
  true,
);

assert.equal(
  shouldSkipCompareFetch({
    requestKey: 'a',
    selectorKey: 'current|s1',
    cachedSelectorKey: null,
    inFlightKey: null,
    failedAt: undefined,
    now: 1000,
    failCooldownMs: 5000,
  }),
  false,
);

assert.notEqual(
  financialPreviewFingerprint({ provisional_total_cost: '1', provisional_total_revenue: '2', provisional_overall_cm_pct: '0.1', blockers: [] }),
  financialPreviewFingerprint({ provisional_total_cost: '2', provisional_total_revenue: '2', provisional_overall_cm_pct: '0.1', blockers: [] }),
);

console.log('liveScenarioCompareLifecycle.selfcheck: ok');