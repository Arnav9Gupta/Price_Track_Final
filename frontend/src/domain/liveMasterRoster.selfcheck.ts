/**
 * Live 96-combination roster coverage — run: npx tsx src/domain/liveMasterRoster.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  LIVE_RESOURCE_CATEGORIES,
  LIVE_RESOURCE_EXPERIENCE,
  LIVE_RESOURCE_ROLES,
} from '../live/liveResourceOptions';
import { resolveReferenceCost } from './calc';
import { ANNUAL_HOURS } from './constants';
import type { AppDatabase } from './types';

const sides = ['Onshore', 'Offshore'] as const;
let count = 0;
for (const side of sides) {
  for (const cat of LIVE_RESOURCE_CATEGORIES) {
    for (const role of LIVE_RESOURCE_ROLES) {
      for (const exp of LIVE_RESOURCE_EXPERIENCE) {
        count += 1;
        const ref = resolveReferenceCost(side, cat, role, exp);
        assert.ok(ref === null || ref.annualCtc === Math.round(ref.refCostPerHour * ANNUAL_HOURS));
      }
    }
  }
}
assert.equal(count, 96);

const db: AppDatabase = {
  cases: [],
  notifs: [],
  costPerm: {},
  policy: { v: 1, cm: 0 },
  adminLog: [],
  importLog: [],
  costMasterConfigured: true,
  costMaster: {
    'Onshore|Analytics|Analyst|3-5 yrs': { cost: 60, by: 'test', ts: '' },
  },
};
const hit = resolveReferenceCost('Onshore', 'Analytics', 'Analyst', '3-5 yrs', db);
assert.equal(hit?.annualCtc, Math.round(60 * ANNUAL_HOURS));
const miss = resolveReferenceCost('Onshore', 'Analytics', 'Analyst', '0-2 yrs', db);
assert.equal(miss, null, 'configured master must not prototype-fallback');

console.log('liveMasterRoster.selfcheck ok — grid', count);