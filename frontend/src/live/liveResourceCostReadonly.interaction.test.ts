import { describe, expect, it } from 'vitest';
import { applyDemoRateFieldChange } from './liveRateInput';
import { resolveEffectiveResourceRates } from '../domain/calc';
import type { ResourceRow } from '../domain/types';
import type { AppDatabase } from '../domain/types';

function testDb(): AppDatabase {
  return {
    cases: [],
    users: [],
    costPerm: {},
    costMasterConfigured: true,
    costMaster: {
      'Offshore|Analytics|Analyst|3-5 yrs': { cost: 22, price: 46, by: 'Pricing Master', ts: '' },
    },
  } as AppDatabase;
}

const row = (): ResourceRow => ({
  id: '1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '12',
  bill: '100',
  covered: 'Yes',
});

describe('database-controlled resource cost', () => {
  it('applyDemoRateFieldChange ignores cost edits', () => {
    const before = row();
    const after = applyDemoRateFieldChange(before, 'cost', '99', 'live');
    expect(after).toBe(before);
  });

  it('resolveEffectiveResourceRates uses master cost when configured', () => {
    const db = testDb();
    const rates = resolveEffectiveResourceRates('Offshore', row(), db);
    expect(rates.cost).toBe(22);
    expect(rates.fromMaster).toBe(true);
  });

  it('manual demo cost input does not override master when configured', () => {
    const db = testDb();
    const mutated = {
      ...row(),
      demoRateInputs: { cost: 99, price: 50 },
      demoRateOverride: true,
    };
    const rates = resolveEffectiveResourceRates('Offshore', mutated, db);
    expect(rates.cost).toBe(22);
    expect(rates.price).toBe(50);
  });

  it('live mode uses authoritative snapshot only and ignores hydrated master map', () => {
    const db = testDb();
    const authoritative = {
      ...row(),
      rateSnapshot: { cost: 34.65, price: 55 },
      demoRateInputs: { cost: 99, price: 60 },
      demoRateOverride: true,
    };
    const rates = resolveEffectiveResourceRates('Offshore', authoritative, db, 'live');
    expect(rates.cost).toBe(34.65);
    expect(rates.price).toBe(60);
  });
});