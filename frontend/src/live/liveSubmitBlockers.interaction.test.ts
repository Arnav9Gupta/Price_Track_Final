import { describe, expect, it } from 'vitest';
import { mergeLiveSubmitBlockers, versionPendingApproval } from './liveSubmitBlockers';
import type { LiveCaseBundle } from '../context/AppDataContext';
import type { PricingCase, Version } from '../domain/types';

const baseCase = { id: 'c1', status: 'In Progress', vs: [{ n: 2, state: 'Submitted' }] } as PricingCase;
const version = { n: 2 } as Version;

describe('liveSubmitBlockers', () => {
  it('detects pending approval on version detail', () => {
    const bundle = {
      approvalDetailsByVersion: {
        2: { request: { status: 'Pending', approval_request_id: 'r1' } },
      },
    } as LiveCaseBundle;
    expect(versionPendingApproval(bundle, 2)).toBe(true);
  });

  it('does not treat ChangesRequested history as pending approval', () => {
    const bundle = {
      approvalDetailsByVersion: {
        2: { request: { status: 'ChangesRequested', approval_request_id: 'r1' } },
      },
    } as LiveCaseBundle;
    expect(versionPendingApproval(bundle, 2)).toBe(false);
    const draftVersion = { n: 3, state: 'Draft' } as Version;
    const merged = mergeLiveSubmitBlockers([[true, 'ok']], bundle, baseCase, draftVersion);
    expect(merged.some((row) => row[1].includes('pending approval'))).toBe(false);
  });

  it('merges backend readiness blockers and pending state', () => {
    const bundle = {
      approvalReadiness: { blockers: ['An approval request is already pending for this pricing case'] },
      approvalDetailsByVersion: {
        2: { request: { status: 'Pending' } },
      },
    } as LiveCaseBundle;
    const merged = mergeLiveSubmitBlockers([[true, 'ok']], bundle, baseCase, version);
    expect(merged.some((row) => row[1].includes('pending approval'))).toBe(true);
    expect(merged.some((row) => row[1].includes('pricing case'))).toBe(true);
  });
});