/** Offline — run: npx tsx src/live/liveSavedCalculation.selfcheck.ts */
import assert from 'node:assert/strict';
import { formatLiveSavedCalculation } from './liveSavedCalculation';

// Test H — unsaved staged financial must not appear without draft_saved_at
assert.equal(formatLiveSavedCalculation({ provisional_total_revenue: 999999 }, null), 'No saved calculation yet.');

// Test G — persisted snapshot with explicit Save Draft timestamp
const saved = formatLiveSavedCalculation(
  { provisional_total_revenue: 686545, provisional_overall_cm_pct: 0.5 },
  '2025-11-17T08:00:00.000Z',
);
assert.match(saved, /Revenue \$686,545/);
assert.match(saved, /CM 50%/);
assert.doesNotMatch(saved, /FIN-0/);

console.log('liveSavedCalculation.selfcheck: ok');