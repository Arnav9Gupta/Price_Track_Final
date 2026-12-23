import { describe, expect, it } from 'vitest';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';

describe('buildFinancialCalculateBody', () => {
  it('includes master-resolved rates when db is provided', () => {
    const row: ResourceRow = {
      id: 'a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d',
      cat: 'Analytics',
      role: 'Senior Analyst',
      exp: '3-5 yrs',
      ppl: '4',
      mo: '6',
      bill: '100',
      covered: 'No',
      notes: '',
    };
    const db = {
      cases: [],
      users: [],
      costMasterConfigured: true,
      costMaster: {
        'Offshore|Analytics|Senior Analyst|3-5 yrs': { cost: 22, price: 46, by: 'Pricing Master', ts: '' },
      },
    } as AppDatabase;
    const withoutDb = buildFinancialCalculateBody({ on: [], off: [row], bench: 0, odc: [] });
    expect(withoutDb.resources[0]?.effective_cost_rate).toBeUndefined();
    expect(withoutDb.bench_loading_pct).toBe('0');
    const withDb = buildFinancialCalculateBody({ on: [], off: [row], bench: 5, odc: [] }, db, undefined, {
      live: true,
    });
    expect(withDb.bench_loading_pct).toBe('0.05');
    expect(withDb.resources[0]?.effective_cost_rate).toBeUndefined();
    expect(withDb.resources[0]?.effective_price_rate).toBe('46');
  });
});