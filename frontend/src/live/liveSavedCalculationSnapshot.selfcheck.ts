/**
 * Saved Calculation resolves from API payload — sessionStorage is cache-only.
 * Run: npx tsx src/live/liveSavedCalculationSnapshot.selfcheck.ts
 */
import assert from 'node:assert/strict';

if (typeof sessionStorage === 'undefined') {
  const store = new Map<string, string>();
  (globalThis as typeof globalThis & { sessionStorage: Storage }).sessionStorage = {
    get length() {
      return store.size;
    },
    key: (i: number) => [...store.keys()][i] ?? null,
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
    clear: () => store.clear(),
  };
}

import { resolveSavedCalculationForBundle } from './liveSavedCalculationSnapshot';

const caseId = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc';
const rev = 'd'.repeat(64);

const fromApi = resolveSavedCalculationForBundle(
  caseId,
  { saved_revision: rev, draft_saved_at: '2026-03-03T10:00:00Z', current_revision: rev },
  {
    saved_revision: rev,
    saved_at: '2026-03-03T10:00:00Z',
    available: true,
    source: 'case_event',
    financial_preview: { provisional_total_revenue: '99000', provisional_overall_cm_pct: '0.28' },
  },
);
assert.equal(fromApi.savedFinancial?.provisional_total_revenue, '99000');

const missing = resolveSavedCalculationForBundle(
  'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
  { saved_revision: rev, draft_saved_at: '2026-03-03T10:00:00Z', current_revision: 'e'.repeat(64) },
  { saved_revision: rev, saved_at: '2026-03-03T10:00:00Z', available: false, financial_preview: null },
);
assert.equal(missing.savedFinancial, null);
assert.equal(missing.draftSavedAt, '2026-03-03T10:00:00Z');

console.log('liveSavedCalculationSnapshot.selfcheck: ok (SQL/browser not run)');