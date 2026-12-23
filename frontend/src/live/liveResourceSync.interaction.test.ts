import { describe, expect, it, vi } from 'vitest';
import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { workHasResolvableUnpersistedRates } from './liveResourceSync';
import { rowToCreatePayload } from './liveResourcePayload';

describe('liveResourceSync rate persistence', () => {
  const db = {
    cases: [],
    users: [],
    costMasterConfigured: true,
    costMaster: {
      'Offshore|Analytics|Senior Analyst|3-5 yrs': { cost: 22, price: 46.2, by: 'Pricing Master', ts: '' },
    },
  } as AppDatabase;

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

  const work: WorkCopy = { on: [], off: [row], bench: 0, odc: [] };

  it('detects unpersisted master-resolvable rates', () => {
    expect(workHasResolvableUnpersistedRates(work, db)).toBe(true);
  });

  it('still flags display-only snapshots without SQL provenance', () => {
    const snap: ResourceRow = {
      ...row,
      rateSnapshot: { cost: 22, price: 46.2 },
    };
    expect(
      workHasResolvableUnpersistedRates({ ...work, off: [snap] }, db),
    ).toBe(true);
  });

  it('does not flag rows hydrated with persisted server rates', () => {
    const persisted: ResourceRow = {
      ...row,
      rateSnapshot: { cost: 22, price: 46.2 },
      source: 'Pricing Master',
      serverEffectiveRatesPersisted: true,
    };
    expect(
      workHasResolvableUnpersistedRates({ ...work, off: [persisted] }, db),
    ).toBe(false);
  });

  it('still flags UI snapshot + source when SQL effective rates were null on hydrate', () => {
    const displayOnly: ResourceRow = {
      ...row,
      rateSnapshot: { cost: 22, price: 46.2 },
      source: 'Pricing Master',
      originalSavedCost: 22,
      serverEffectiveRatesPersisted: false,
    };
    expect(
      workHasResolvableUnpersistedRates({ ...work, off: [displayOnly] }, db),
    ).toBe(true);
  });

  it('serializes master effective rates without client provenance claims', () => {
    const body = rowToCreatePayload(row, 'Offshore', db);
    expect(body.effective_cost_rate).toBeUndefined();
    expect(body.effective_price_rate).toBe('46.2');
    expect(body.rate_source_ref).toBeUndefined();
    if (body.rate_currency != null) expect(body.rate_currency).toBe('USD');
  });

  it('does not send client cost override when pricing master is configured', () => {
    const manual: ResourceRow = {
      ...row,
      demoRateOverride: true,
      demoRateInputs: { cost: 30, price: 70 },
      rateSnapshot: { cost: 30, price: 70 },
    };
    const body = rowToCreatePayload(manual, 'Offshore', db);
    expect(body.effective_cost_rate).toBeUndefined();
    expect(body.effective_price_rate).toBe('70');
  });
});