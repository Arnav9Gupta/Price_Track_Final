import { strict as assert } from 'node:assert';
import { USERS } from '../domain/constants';
import { opportunityViewForUser, usesDedicatedOpportunityPage } from './roleOpportunityView';

const byId = (id: string) => USERS.find((u) => u.id === id)!;

assert.equal(opportunityViewForUser(byId('aarav')), 'pricing_workspace');
assert.equal(opportunityViewForUser(byId('priya')), 'client_partner');
assert.equal(opportunityViewForUser(byId('asha')), 'admin');
assert.equal(opportunityViewForUser(byId('hr1')), 'employee_cost_request');
assert.equal(opportunityViewForUser(byId('neha')), 'pricing_approval_review');
assert.equal(usesDedicatedOpportunityPage('employee_cost_request'), true);
assert.equal(usesDedicatedOpportunityPage('pricing_workspace'), false);