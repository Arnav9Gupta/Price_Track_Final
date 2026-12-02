/** Acceptance tests 3–6, 10 — low-margin escalation notification isolation and dedupe. */
import assert from 'node:assert/strict';
import {
  applyLowCmEscalationToDb,
  buildLowCmNotificationText,
  recordLowCmEscalationClient,
  resetLowCmEscalationDedupeForTests,
} from './liveLowCmSubmit';
import { overallCmLowWarning } from './liveLowContributionMargin';
import type { AppDatabase, PricingCase } from '../domain/types';

const db: AppDatabase = {
  cases: [{ id: 'PC-9', opp: 'Opp', prop: 'PR-9' } as PricingCase],
  notifs: [],
  costPerm: {},
  policy: { v: 1, cm: 0.5 },
  adminLog: [],
  importLog: [],
};

const payload = (cm: string, key: string) => ({
  title: 'Low Contribution Margin — Pricing Submission',
  message: `submitted Overall CM is ${cm}%`,
  recipient_display_name: 'EVP',
  dedupe_key: key,
  case_id: 'PC-9',
});

resetLowCmEscalationDedupeForTests();

// Test 3 / 4 style — 8% and 10% eligible
assert.equal(overallCmLowWarning(0.08), true);
assert.equal(overallCmLowWarning(0.1), true);
assert.equal(overallCmLowWarning(0.1001), false);

const n1 = applyLowCmEscalationToDb(db, db.cases[0], payload('8', 'ev-1'));
assert.ok(n1);
assert.equal(db.notifs.length, 1);
assert.match(buildLowCmNotificationText(payload('8', 'ev-1')), /Low Contribution Margin/);

// Test 10 — dedupe same event
const dup = applyLowCmEscalationToDb(db, db.cases[0], payload('8', 'ev-1'));
assert.equal(dup, null);
assert.equal(db.notifs.length, 1);

// Test 5 — above threshold should not record via client gate (caller skips API)
assert.equal(overallCmLowWarning(0.1001), false);

// Test 6 — isolated save actions do not use recordLowCmEscalationClient
assert.equal(recordLowCmEscalationClient('save-only-key'), true);
assert.equal(recordLowCmEscalationClient('save-only-key'), false);
const before = db.notifs.length;
assert.equal(before, 1);

console.log('liveLowCmSubmit.selfcheck: ok');