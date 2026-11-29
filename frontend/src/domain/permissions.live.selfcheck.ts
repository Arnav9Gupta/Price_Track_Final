/**
 * Live editability rules — run: npx tsx src/domain/permissions.live.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { odcDefaults } from '../domain/odc';
import type { LiveCaseBundle } from '../context/AppDataContext';
import type { PricingCase } from '../domain/types';
import { canEditCase, canEditLiveResources, canEditLiveWorkingDraft, liveEditBlockReason } from './permissions';

const bundle = (writable: boolean | null, status: string | null = 'Editable'): LiveCaseBundle => ({
  draftRevision: 'a'.repeat(64),
  draftStatus: status,
  resourcesWritable: writable,
  financial: null,
  approvalReadiness: null,
  approvalHistory: null,
  agreementStatus: null,
  versions: [],
});

function approvedCase(): PricingCase {
  return {
    id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
    opp: 'Test',
    oppId: '006',
    prop: 'P',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: '—',
    cp: '—',
    bur: '—',
    src: null,
    status: 'Approved',
    vs: [
      {
        n: 3,
        state: 'Working Draft',
        on: [],
        off: [],
        bench: 0,
        by: 'API',
        ts: '',
        savedSig: null,
        savedRes: null,
        odc: odcDefaults(),
      },
    ],
    ev: [],
    quote: null,
    route: null,
  };
}

const c = approvedCase();
const user = { id: 'live-session', name: 'dev@corp', role: 'Live', cls: 'est' as const, cost: false };

assert.equal(canEditLiveWorkingDraft(c, 3), true, 'Approved case must not block working draft view');
assert.equal(canEditLiveResources(c, 3, bundle(true)), true, 'Tech COE writable from API');
assert.equal(canEditLiveResources(c, 3, bundle(false)), false, 'Unassigned user');
assert.equal(canEditLiveResources(c, 3, bundle(null)), false, 'Missing capability stays read-only');
assert.equal(canEditLiveResources(c, 3, bundle(true, 'Locked')), false, 'Non-editable draft');
assert.equal(canEditCase(c, user, 3, 'live', bundle(true)), true);
assert.equal(canEditCase(c, user, 3, 'live', bundle(false)), false);
assert.equal(canEditCase(c, user, 3, 'preview'), false, 'Preview still needs estimator match');
assert.match(liveEditBlockReason(c, 3, bundle(false)), /denied resource writes/);
assert.match(liveEditBlockReason(c, 3, bundle(null)), /not loaded/);

console.log('permissions.live.selfcheck: ok');