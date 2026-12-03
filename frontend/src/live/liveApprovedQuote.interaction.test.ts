import { describe, expect, it } from 'vitest';
import { applyApprovedQuotesToCase, resolveApprovedQuoteForView } from './liveApprovedQuote';
import { odcDefaults } from '../domain/odc';
import type { PricingCase } from '../domain/types';

function baseCase(quote: number): PricingCase {
  return {
    id: 'c1',
    opp: 'Opp',
    oppId: 'o1',
    prop: 'P-1',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: '—',
    cp: '—',
    bur: '—',
    src: 600_000,
    status: 'Approved',
    vs: [
      {
        n: 1,
        state: 'Approved',
        on: [],
        off: [],
        bench: 0,
        by: 't',
        ts: '2026-01-01',
        savedSig: null,
        savedRes: { cost: null, rev: 650_000, cm: null, ts: '2026-01-01', odc: odcDefaults() },
        odc: odcDefaults(),
      },
      {
        n: 2,
        state: 'Working Draft',
        on: [],
        off: [],
        bench: 0,
        by: 't',
        ts: '2026-02-01',
        savedSig: null,
        savedRes: null,
        odc: odcDefaults(),
      },
    ],
    ev: [],
    quote,
    route: null,
  };
}

describe('approved quote hydration contract', () => {
  it('keeps historical approved revenue while working draft quote drifts', () => {
    const payload = {
      latest_total_revenue: '686545',
      by_version_number: { '1': '650000', '2': '700000' },
      source: 'version_financial_result',
    };
    const next = applyApprovedQuotesToCase(baseCase(500_000), payload);
    expect(next.quote).toBe(686_545);
    expect(next.vs[0].savedRes?.rev).toBe(650_000);
    expect(resolveApprovedQuoteForView(next, 1, null, payload)).toBe(650_000);
    expect(resolveApprovedQuoteForView(next, 2, null, payload)).toBe(686_545);
    const workingFinancial = { provisional_total_revenue: 999_999 };
    expect(resolveApprovedQuoteForView(next, 1, workingFinancial, payload)).toBe(650_000);
  });
});