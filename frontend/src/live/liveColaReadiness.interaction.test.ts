import { describe, expect, it } from 'vitest';
import type { PricingCase, Version } from '../domain/types';
import { runCaseChecks } from '../domain/caseChecks';
import { liveColaCheckFromReadiness, resolveLiveColaReadiness } from './liveColaReadiness';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import type { WorkCopy } from '../domain/types';

const renewalPt5a: RenewalReviewApi = {
  mandatory_cola: true,
  version_cola_pct: 3,
  master_cola_pct: 3,
  version_number: 1,
  client_partner_review: 'Pending',
  prior_sow_weekly_hours: 320,
  actual_weekly_hours: 360,
};

function renewalCase(): PricingCase {
  const v: Version = { n: 1, state: 'Working Draft', on: [{ id: '1' } as Version['on'][0]], off: [] };
  return {
    id: 'PT5A-2026-0003',
    type: 'Renewal',
    region: 'US',
    bur: 'lead',
    vs: [v],
  } as PricingCase;
}

const work: WorkCopy = { on: [{ id: '1', cat: 'A', role: 'R', exp: 'x', ppl: '1', mo: '1', bill: '100', covered: 'No', notes: '' }], off: [], bench: 5, odc: [] };

describe('resolveLiveColaReadiness', () => {
  it('is ready for mandatory COLA with version snapshot and pending Client Partner review', () => {
    const c = renewalCase();
    const v = c.vs[0];
    const readiness = resolveLiveColaReadiness(c, v, renewalPt5a, 3);
    expect(readiness.status).toBe('ready');
    expect(liveColaCheckFromReadiness(readiness)).toBeNull();
  });

  it('does not emit finance-awaiting while renewal review bundle is still loading', () => {
    const c = renewalCase();
    const v = c.vs[0];
    const readiness = resolveLiveColaReadiness(c, v, undefined, null);
    expect(readiness.status).toBe('loading');
    const checks = runCaseChecks(c, v, work, false, undefined, true, undefined);
    expect(checks.some((row) => row[1].includes('COLA awaits Finance'))).toBe(false);
  });

  it('matches table authority when version row lacks snapshot but API has version_cola_pct', () => {
    const c = renewalCase();
    const v = { ...c.vs[0], mandatoryCola: false, colaSnapshot: undefined };
    const checks = runCaseChecks(c, v, work, false, undefined, true, renewalPt5a);
    expect(checks.some((row) => row[1].includes('COLA awaits Finance'))).toBe(false);
    expect(checks.some((row) => row[1].includes('All checks passed'))).toBe(true);
  });

  it('reports missing mandatory snapshot when required and no version pct', () => {
    const c = renewalCase();
    const v = c.vs[0];
    const api: RenewalReviewApi = { mandatory_cola: true, version_cola_pct: null, version_number: 1 };
    const readiness = resolveLiveColaReadiness(c, v, api, null);
    expect(readiness.status).toBe('missing_mandatory_snapshot');
    expect(readiness.checkMessage).toMatch(/snapshot missing/i);
  });

  it('reports Client Partner review pending for non-mandatory when master exists', () => {
    const c = renewalCase();
    const v = { ...c.vs[0], mandatoryCola: false };
    const api: RenewalReviewApi = {
      mandatory_cola: false,
      master_cola_pct: 3,
      client_partner_review: 'Pending',
    };
    const readiness = resolveLiveColaReadiness(c, v, api, 3);
    expect(readiness.status).toBe('client_partner_review_pending');
  });
});