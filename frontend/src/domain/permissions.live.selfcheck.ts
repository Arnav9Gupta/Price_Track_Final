import assert from 'node:assert/strict';
import { costOk, revOk } from './permissions';
import type { AppDatabase, DemoUser } from './types';

const db = { costPerm: { hr1: true } } as unknown as AppDatabase;
const hr: DemoUser = { id: 'hr1', name: 'HR SPOC 1', role: 'HR', cls: 'hr' };

assert.equal(costOk(hr, db, 'preview'), false);
assert.equal(costOk(hr, db, 'live'), true);
assert.equal(revOk(hr, db, 'live'), true);
assert.equal(revOk(hr, undefined, 'preview'), false);

console.log('permissions.live.selfcheck: ok');