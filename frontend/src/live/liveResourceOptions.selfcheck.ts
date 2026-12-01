/**
 * Run: npx tsx src/live/liveResourceOptions.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  LIVE_RESOURCE_CATEGORIES,
  LIVE_RESOURCE_EXPERIENCE,
  LIVE_RESOURCE_PLACEHOLDERS,
  LIVE_RESOURCE_ROLES,
  isLiveCategory,
  isLiveExperience,
  isLiveRole,
  normalizeLiveExperience,
} from './liveResourceOptions';

assert.deepEqual([...LIVE_RESOURCE_CATEGORIES], ['Analytics', 'Data Engineering', 'BI', 'AIML']);
assert.deepEqual([...LIVE_RESOURCE_ROLES], ['Analyst', 'Senior Analyst', 'Lead Analyst']);
assert.deepEqual([...LIVE_RESOURCE_EXPERIENCE], ['0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs']);
assert.equal(LIVE_RESOURCE_PLACEHOLDERS.cat, 'Select Category');
assert.equal(normalizeLiveExperience('3\u20135 yrs'), '3-5 yrs');
assert.equal(isLiveCategory('AIML'), true);
assert.equal(isLiveRole('Lead Analyst'), true);
assert.equal(isLiveExperience('10+ yrs'), true);

console.log('liveResourceOptions.selfcheck: ok');