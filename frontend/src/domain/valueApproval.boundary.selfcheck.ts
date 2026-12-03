/** Acceptance tests 7–8 — GM and opportunity value approval boundaries. */
import assert from 'node:assert/strict';
import { VALUE_POLICY_META, valueApprovalPlan } from './valueApproval';
import type { PricingCase, Version } from './types';

const baseCase = {
  id: 'PC-1',
  src: 500_000,
  bur: 'Neha',
} as PricingCase;

const v = (gm: number): Version =>
  ({
    gm,
    n: 1,
    on: [],
    off: [],
    bench: 5,
  }) as Version;

function roles(amount: number, gm: number) {
  return valueApprovalPlan({ ...baseCase, src: amount } as PricingCase, v(gm)).roles;
}

assert.deepEqual(roles(249_999, 0.2), ['SalesLead']);
assert.deepEqual(roles(250_000, 0.6), ['BU', 'SalesLead']);
assert.deepEqual(roles(1_000_000, 0.6), ['BU', 'SalesLead']);
assert.deepEqual(roles(1_000_001, 0.6), ['BU', 'SalesLead', 'EVP']);

// Test 7 @ $500k
assert.deepEqual(roles(500_000, 0.5001), ['BU', 'SalesLead']);
assert.deepEqual(roles(500_000, 0.5), ['BU', 'SalesLead', 'EVP']);
assert.deepEqual(roles(500_000, 0.4999), ['BU', 'SalesLead', 'EVP']);

assert.ok(VALUE_POLICY_META.gmBoundary === 0.5);

console.log('valueApproval.boundary.selfcheck: ok');