/**
 * Contract tests for main Save draft vs section Additional Costs persistence.
 * Run: npx tsx src/live/liveWorkspaceDraft.integration.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = dirname(fileURLToPath(import.meta.url));
const workspaceSave = readFileSync(join(dir, 'liveWorkspaceSave.ts'), 'utf8');
const liveContext = readFileSync(join(dir, 'LiveContext.tsx'), 'utf8');
const overlay = readFileSync(join(dir, '../components/case/CaseOverlay.tsx'), 'utf8');

const draftFn = workspaceSave.slice(
  workspaceSave.indexOf('export async function saveLiveWorkspaceDraft'),
  workspaceSave.indexOf('export async function saveLiveWorkspace('),
);
assert.match(draftFn, /if \(options\.saveResources\)/);
assert.match(draftFn, /await syncResourceWork/);
assert.match(draftFn, /if \(!options\.saveAdditionalCosts\)/);
assert.doesNotMatch(draftFn, /saveResources[\s\S]*saveAdditionalCosts[\s\S]*syncResourceWork[\s\S]*syncResourceWork/s);

const acSave = liveContext.slice(
  liveContext.indexOf('saveAdditionalCosts: async'),
  liveContext.indexOf('deleteResourceRow: async'),
);
assert.doesNotMatch(acSave, /syncResourceWork|saveLiveWorkspaceDraft|openCaseHydrated/);

const workspaceDraft = liveContext.slice(
  liveContext.indexOf('saveWorkspaceDraft: async'),
  liveContext.indexOf('saveAdditionalCosts: async'),
);
assert.match(workspaceDraft, /saveLiveWorkspaceDraft/);
assert.match(workspaceDraft, /saveAdditionalCosts: acDirty/);
assert.match(workspaceDraft, /includeAdditionalCosts/);

const actionBar = overlay.slice(overlay.indexOf('function ActionBar'), overlay.indexOf('function ActionBar') + 4800);
assert.match(actionBar, /disabled=\{!!blockedReopen \|\| !workspaceDirty \|\| !!resourceBaselineMissing\}/);
assert.match(actionBar, /onClick=\{onSaveWorkspace\}/);
assert.match(actionBar, /Save draft/);
assert.doesNotMatch(actionBar, /Save resource changes/);

const acHandler = overlay.slice(
  overlay.indexOf('onSave={() => {'),
  overlay.indexOf('onSave={() => {') + 600,
);
assert.match(acHandler, /saveAdditionalCosts\(staged\)/);
assert.doesNotMatch(acHandler, /saveWorkspaceDraft|saveResourceChanges/);

console.log('liveWorkspaceDraft.integration.selfcheck: ok (browser/SQL not run)');