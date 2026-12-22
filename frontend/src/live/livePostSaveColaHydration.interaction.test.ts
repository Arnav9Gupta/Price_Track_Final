import { describe, expect, it } from 'vitest';
import type { PricingCase, Version } from '../domain/types';
import { syncPricingCaseRenewalColaFromReview } from './liveColaHydration';
import { runCaseChecks } from '../domain/caseChecks';
import type { WorkCopy } from '../domain/types';

describe('post-save COLA sync onto pricing case', () => {
  const work: WorkCopy = {
    on: [{ id: '1', cat: 'A', role: 'R', exp: 'x', ppl: '1', mo: '1', bill: '100', covered: 'No', notes: '' }],
    off: [],
    bench: 5,
    odc: [],
  };

  it('aligns db version with renewal-review bundle after resource-only hydrate shape', () => {
    const v: Version = {
      n: 1,
      state: 'Draft',
      on: work.on,
      off: [],
      bench: 5,
      odc: [],
    };
    const hydrated: PricingCase = {
      id: 'PT5A-2026-0003',
      type: 'Renewal',
      region: 'US',
      bur: 'x',
      vs: [v],
    } as PricingCase;

    const synced = syncPricingCaseRenewalColaFromReview(hydrated, {
      mandatory_cola: true,
      version_cola_pct: 3,
      version_number: 1,
      client_partner_review: 'Pending',
      master_cola_pct: 3,
    });

    const checks = runCaseChecks(
      synced,
      synced.vs[0],
      work,
      false,
      undefined,
      true,
      {
        mandatory_cola: true,
        version_cola_pct: 3,
        version_number: 1,
        client_partner_review: 'Pending',
      },
      false,
      3,
    );
    expect(synced.vs[0].colaSnapshot?.pct).toBe(3);
    expect(synced.vs[0].mandatoryCola).toBe(true);
    expect(checks.some((row) => row[1].includes('COLA awaits Finance'))).toBe(false);
  });
});