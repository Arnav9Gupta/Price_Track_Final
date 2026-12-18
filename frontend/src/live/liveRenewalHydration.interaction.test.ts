import { describe, expect, it } from 'vitest';
import type { PricingCase, Version } from '../domain/types';
import { applyRenewalReviewHydration } from './liveRenewalHydration';

describe('applyRenewalReviewHydration', () => {
  it('syncs mandatory COLA snapshot from renewal review API', () => {
    const c: PricingCase = {
      id: 'case-1',
      region: 'APAC',
      vs: [],
    } as PricingCase;
    const v: Version = { n: 1, state: 'Draft', on: [], off: [] };
    applyRenewalReviewHydration(c, v, {
      mandatory_cola: true,
      version_cola_pct: 3,
      region: 'APAC',
      client_partner_review: 'Pending',
    });
    expect(v.mandatoryCola).toBe(true);
    expect(v.colaSnapshot?.pct).toBe(3);
  });
});