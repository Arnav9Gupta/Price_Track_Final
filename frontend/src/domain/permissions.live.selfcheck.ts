import assert from 'node:assert/strict';
import { canEditLiveAdditionalCosts, costOk, revOk } from './permissions';
import type { AppDatabase, DemoUser, PricingCase } from './types';

const db = { costPerm: { hr1: true } } as unknown as AppDatabase;
const hr: DemoUser = { id: 'hr1', name: 'HR SPOC 1', role: 'HR', cls: 'hr' };

assert.equal(costOk(hr, db, 'preview'), false);
assert.equal(costOk(hr, db, 'live'), true);
assert.equal(revOk(hr, db, 'live'), true);
assert.equal(revOk(hr, undefined, 'preview'), false);

const caseStub = {
  vs: [{ n: 1, state: 'Working Draft', on: [], off: [], bench: 0, by: '', ts: '' }],
  status: 'In Progress',
} as unknown as PricingCase;
const aarav: DemoUser = { id: 'aarav', name: 'Aarav Rao', role: 'Tech COE', cls: 'est', cost: true };
const dbFin = { costPerm: { aarav: true, ceo: true } } as unknown as AppDatabase;
assert.equal(
  canEditLiveAdditionalCosts(caseStub, aarav, 1, dbFin, 'live', {
    draftStatus: 'Editable',
    resourcesWritable: true,
    draftRevision: null,
    financial: null,
    approvalReadiness: null,
    approvalHistory: null,
    agreementStatus: null,
    versions: [],
    scenarios: null,
  }),
  true,
);
assert.equal(
  canEditLiveAdditionalCosts(caseStub, aarav, 1, dbFin, 'live', {
    draftStatus: 'Editable',
    resourcesWritable: false,
    draftRevision: null,
    financial: null,
    approvalReadiness: null,
    approvalHistory: null,
    agreementStatus: null,
    versions: [],
    scenarios: null,
  }),
  false,
  'financial_view alone must not enable Additional Costs write',
);

console.log('permissions.live.selfcheck: ok');