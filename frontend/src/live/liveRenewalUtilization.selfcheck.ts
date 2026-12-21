import assert from 'node:assert/strict';
import { computeUtilization } from '../domain/renewalUtilization';

assert.deepEqual(computeUtilization({ contractedWeeklyHours: 160, actualWeeklyHours: 160 }).extraResources, 0);
assert.equal(computeUtilization({ contractedWeeklyHours: 160, actualWeeklyHours: 120 }).status, 'underutilized');
assert.deepEqual(computeUtilization({ contractedWeeklyHours: 160, actualWeeklyHours: 200 }).extraResources, 1);
const half = computeUtilization({ contractedWeeklyHours: 160, actualWeeklyHours: 180 });
assert.equal(half.extraResources, 0.5);
assert.equal(half.roundingTbc, true);
assert.equal(half.status, 'overutilized');
assert.match(half.decision, /exceed prior SOW/);
assert.match(
  computeUtilization({ contractedWeeklyHours: 160, actualWeeklyHours: 160 }).decision,
  /Regional COLA applies/,
);

console.log('liveRenewalUtilization.selfcheck: ok');