import { describe, expect, it } from 'vitest';
import { tasks } from './dashboardHelpers';
import { USERS } from '../../domain/constants';
import { odcDefaults } from '../../domain/odc';
import type { PricingCase } from '../../domain/types';

function caseRow(status: string, route: PricingCase['route']): PricingCase {
  return {
    id: 'PC-10',
    opp: 'Opp',
    oppId: 'o1',
    prop: 'P',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: 'Aarav Rao',
    cp: '—',
    bur: '—',
    src: 600_000,
    status,
    vs: [
      {
        n: 1,
        state: 'Working Draft',
        on: [],
        off: [],
        bench: 0,
        by: 't',
        ts: '2026-01-01',
        savedSig: null,
        savedRes: null,
        odc: odcDefaults(),
      },
    ],
    ev: [],
    quote: null,
    route,
  };
}

describe('Needs my attention', () => {
  it('surfaces reviewer queue for assigned BU step', () => {
    const user = USERS.find((u) => u.id === 'neha')!;
    const c = caseRow('Submitted for BU Approval', {
      ver: 1,
      steps: [{ role: 'BU', who: 'Neha Kapoor', dec: null }],
    });
    const rows = tasks(user, [c]);
    expect(rows.some((r) => r[2] === 'sec-rev' && String(r[1]).includes('Review'))).toBe(true);
  });
});