/**
 * Verifies Live action bar Save draft (workspace) vs Additional Costs section isolation.
 * Run: npx tsx src/live/liveActionBarIsolation.selfcheck.ts
 */
import { strict as assert } from 'assert';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = dirname(fileURLToPath(import.meta.url));
const overlay = readFileSync(join(dir, '../components/case/CaseOverlay.tsx'), 'utf8');
const live = readFileSync(join(dir, 'LiveContext.tsx'), 'utf8');

const actionBar = overlay.slice(overlay.indexOf('function ActionBar'), overlay.indexOf('function ActionBar') + 4800);
assert.match(actionBar, /disabled=\{!!blockedReopen \|\| !workspaceDirty \|\| !!resourceBaselineMissing\}/);
assert.match(actionBar, /onSaveWorkspace/);

const resourceSave = live.slice(
  live.indexOf('saveAdditionalCosts: async'),
  live.indexOf('deleteResourceRow: async'),
);
assert.doesNotMatch(resourceSave, /syncResourceWork|saveLiveWorkspaceDraft|openCaseHydrated/);

const workspaceSave = live.slice(
  live.indexOf('saveWorkspaceDraft: async'),
  live.indexOf('saveAdditionalCosts: async'),
);
assert.match(workspaceSave, /saveLiveWorkspaceDraft/);
assert.match(workspaceSave, /saveResources: resourceDirty/);
assert.match(workspaceSave, /saveAdditionalCosts: acDirty/);

console.log('liveActionBarIsolation.selfcheck: ok');