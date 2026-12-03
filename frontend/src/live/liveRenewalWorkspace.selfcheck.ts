import assert from 'node:assert/strict';
import { TYPES } from '../domain/constants';
import { isRenewal } from '../domain/deckHelpers';
import { hideRenewalReviewForUser, canManageRegionalColaLive } from './liveRenewalPermissions';
import type { DemoUser, PricingCase } from '../domain/types';

const renewal = { oppType: TYPES[0] } as PricingCase;
const nbe = { oppType: TYPES[1] } as PricingCase;
assert.equal(isRenewal(renewal), true);
assert.equal(isRenewal(nbe), false);

const hr = { cls: 'hr', id: 'hr1', name: 'HR', role: 'HR' } as DemoUser;
assert.equal(hideRenewalReviewForUser(hr), true);

const est = { cls: 'est', id: 'est1', name: 'Est', role: 'Tech COE' } as DemoUser;
assert.equal(canManageRegionalColaLive(est), false);
assert.equal(canManageRegionalColaLive({ cls: 'admin', id: 'asha', name: 'Admin', role: 'Admin' } as DemoUser), true);

console.log('liveRenewalWorkspace.selfcheck: ok');