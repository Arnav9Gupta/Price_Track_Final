import { describe, expect, it } from 'vitest';
import { resolveFinancialQuoteComparison } from './liveFinancialQuoteComparison';
import { resolveLiveWorkspaceFinancialDisplay } from './liveWorkspaceFinancialDisplay';
import { seedMinimalCase } from '../test/seedMinimalCase';

describe('resolveFinancialQuoteComparison', () => {
  const { c, user, db } = seedMinimalCase();

  it('editable live draft quote equals authoritative total revenue', () => {
    const api = {
      status: 'ok',
      blockers: [],
      provisional_total_revenue: '450893',
      provisional_total_cost: '200000',
      provisional_overall_cm_pct: '0.5',
    };
    const liveDisplay = resolveLiveWorkspaceFinancialDisplay({
      mode: 'live',
      user,
      db: { ...db, costPerm: { [user.id]: true } },
      apiFinancial: api,
    });
    const row = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: true,
      c: { ...c, src: 158_000 },
      liveDisplay,
      apiFinancial: api,
    });
    expect(row.quoteAmount).toBe(450_893);
    expect(row.isProvisionalQuote).toBe(true);
    expect(row.difference).toBe(450_893 - 158_000);
  });

  it('computes negative and zero difference with full precision', () => {
    const pos = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: true,
      c: { ...c, src: 500_000 },
      liveDisplay: {
        source: 'workspace_preview',
        revenue: 450_893.44,
        cost: 1,
        cm: 0.5,
        onshoreCost: null,
        offshoreCost: null,
        benchCost: null,
        benchBaseCost: null,
        chargeableUnusedCost: null,
        additionalCost: null,
        calculationBlockers: [],
        quoteBlockers: [],
        officialQuoteBlocked: false,
        blockers: [],
        permissionBlocked: false,
        revenueLabel: '',
        costLabel: '',
        cmLabel: '',
      },
      apiFinancial: { status: 'ok', blockers: [] },
    });
    expect(pos.difference).toBeCloseTo(-49_106.56, 4);

    const zero = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: true,
      c: { ...c, src: 100 },
      liveDisplay: {
        source: 'workspace_preview',
        revenue: 100,
        cost: 1,
        cm: 0.5,
        onshoreCost: null,
        offshoreCost: null,
        benchCost: null,
        benchBaseCost: null,
        chargeableUnusedCost: null,
        additionalCost: null,
        calculationBlockers: [],
        quoteBlockers: [],
        officialQuoteBlocked: false,
        blockers: [],
        permissionBlocked: false,
        revenueLabel: '',
        costLabel: '',
        cmLabel: '',
      },
      apiFinancial: { status: 'ok', blockers: [] },
    });
    expect(zero.difference).toBe(0);
  });

  it('preserves official approved quote for historical views', () => {
    const row = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: false,
      viewingHistorical: true,
      revenueVisible: true,
      c,
      approvedQuote: 686_545,
      liveDisplay: {
        source: 'historical',
        revenue: 100,
        cost: 1,
        cm: 0.5,
        onshoreCost: null,
        offshoreCost: null,
        benchCost: null,
        benchBaseCost: null,
        chargeableUnusedCost: null,
        additionalCost: null,
        calculationBlockers: [],
        quoteBlockers: [],
        officialQuoteBlocked: false,
        blockers: [],
        permissionBlocked: false,
        revenueLabel: '',
        costLabel: '',
        cmLabel: '',
      },
    });
    expect(row.quoteAmount).toBe(686_545);
    expect(row.isProvisionalQuote).toBe(false);
  });

  it('returns null difference when opportunity amount is missing', () => {
    const row = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: true,
      c: { ...c, src: null as unknown as number },
      liveDisplay: {
        source: 'workspace_preview',
        revenue: 100,
        cost: 1,
        cm: 0.5,
        onshoreCost: null,
        offshoreCost: null,
        benchCost: null,
        benchBaseCost: null,
        chargeableUnusedCost: null,
        additionalCost: null,
        calculationBlockers: [],
        quoteBlockers: [],
        officialQuoteBlocked: false,
        blockers: [],
        permissionBlocked: false,
        revenueLabel: '',
        costLabel: '',
        cmLabel: '',
      },
    });
    expect(row.opportunityAmount).toBeNull();
    expect(row.canComputeDifference).toBe(false);
  });

  it('blocks difference when currencies differ', () => {
    const row = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: true,
      c: { ...c, cur: 'USD', src: 100 },
      liveDisplay: {
        source: 'workspace_preview',
        revenue: 200,
        cost: 1,
        cm: 0.5,
        onshoreCost: null,
        offshoreCost: null,
        benchCost: null,
        benchBaseCost: null,
        chargeableUnusedCost: null,
        additionalCost: null,
        calculationBlockers: [],
        quoteBlockers: [],
        officialQuoteBlocked: false,
        blockers: [],
        permissionBlocked: false,
        revenueLabel: '',
        costLabel: '',
        cmLabel: '',
      },
      apiFinancial: { status: 'ok', blockers: [], currency_code: 'EUR' },
    });
    expect(row.canComputeDifference).toBe(false);
    expect(row.difference).toBeNull();
  });

  it('respects revenue permission without leaking difference', () => {
    const row = resolveFinancialQuoteComparison({
      mode: 'live',
      editable: true,
      viewingHistorical: false,
      revenueVisible: false,
      c,
      liveDisplay: null,
    });
    expect(row.revenueRestricted).toBe(true);
    expect(row.difference).toBeNull();
  });
});