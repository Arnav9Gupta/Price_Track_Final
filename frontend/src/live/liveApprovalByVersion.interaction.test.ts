import { describe, expect, it } from 'vitest';
import { applyVersionApprovalView, approvalRequestIdForVersion, routeForVersionDetail } from './liveApprovalByVersion';
import type { PricingCase } from '../domain/types';
import { odcDefaults } from '../domain/odc';

function stubCase(vs: PricingCase['vs']): PricingCase {
  return {
    id: 'c1',
    opp: 'O',
    oppId: 'o',
    prop: 'P',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: '—',
    cp: '—',
    bur: '—',
    src: 1,
    status: 'In Progress',
    vs,
    ev: [],
    quote: null,
    route: null,
  };
}

describe('version-specific approval hydration', () => {
  it('binds route only to selected version', () => {
    const detail = {
      request: {
        approval_request_id: 'r1',
        status: 'ChangesRequested',
        route_snapshot: '{"revenue":"600000","gm":"0.45"}',
      },
      steps: [
        {
          reviewer_role_key: 'bu_head',
          reviewer_display_name: 'Neha Kapoor',
          sequence_number: 1,
          status: 'Approved',
        },
        {
          reviewer_role_key: 'sales_lead',
          reviewer_display_name: 'Sales Lead',
          sequence_number: 2,
          status: 'Approved',
        },
      ],
      decisions: [],
    };
    const c = stubCase([
      { n: 1, state: 'Returned', on: [], off: [], bench: 0, by: 't', ts: '1', savedSig: null, savedRes: null, odc: odcDefaults() },
      { n: 2, state: 'Draft', on: [], off: [], bench: 0, by: 't', ts: '2', savedSig: null, savedRes: null, odc: odcDefaults() },
    ]);
    const next = applyVersionApprovalView(c, 1, detail);
    expect(routeForVersionDetail(detail, 1)?.steps.length).toBe(2);
    expect(next.vs[0].approvalSnapshot).not.toBeNull();
    expect(next.vs[1].approvalSnapshot ?? null).toBeNull();
  });

  it('resolves request id by version_id', () => {
    const id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
    const req = approvalRequestIdForVersion(
      [{ version_id: id, approval_request_id: 'req-2', status: 'Approved' }],
      id,
    );
    expect(req).toBe('req-2');
  });
});