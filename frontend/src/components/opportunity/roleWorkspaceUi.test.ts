import { strict as assert } from 'node:assert';
import { USERS } from '../../domain/constants';
import { canCollapseFinancialSummary, usesReviewerWorkspaceChrome } from './roleWorkspaceUi';

const byId = (id: string) => USERS.find((u) => u.id === id)!;

assert.equal(usesReviewerWorkspaceChrome(byId('neha')), true);
assert.equal(usesReviewerWorkspaceChrome(byId('hr1')), true);
assert.equal(usesReviewerWorkspaceChrome(byId('aarav')), false);
assert.equal(usesReviewerWorkspaceChrome(byId('priya')), false);
assert.equal(usesReviewerWorkspaceChrome(byId('asha')), false);
assert.equal(canCollapseFinancialSummary(byId('aarav')), true);
assert.equal(canCollapseFinancialSummary(byId('neha')), false);