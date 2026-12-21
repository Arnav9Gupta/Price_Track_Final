import { describe, expect, it } from 'vitest';
import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { captureResourceBaseline } from './liveResourceBaseline';
import { liveWorkspacePending } from './liveWorkspaceDomains';

describe('liveWorkspacePending after authoritative rate hydration', () => {
  const db = {
    cases: [],
    users: [],
    costMasterConfigured: true,
    costMaster: {
      'Offshore|Analytics|Senior Analyst|3-5 yrs': { cost: 22, price: 46.2, by: 'Pricing Master', ts: '' },
    },
  } as AppDatabase;

  const row: ResourceRow = {
    id: '8da582e0-1176-4c4a-ab17-b0ccb5998fe8',
    cat: 'Analytics',
    role: 'Senior Analyst',
    exp: '3-5 yrs',
    ppl: '4',
    mo: '6',
    bill: '100',
    covered: 'No',
    notes: '',
    rateSnapshot: { cost: 22, price: 46.2 },
    source: 'Pricing Master',
    serverEffectiveRatesPersisted: true,
  };

  const work: WorkCopy = { on: [], off: [row], bench: 0, odc: [] };
  const baseline = captureResourceBaseline(work);

  it('is not pending when server confirmed effective rates and baseline matches', () => {
    expect(liveWorkspacePending(work, baseline, null, db)).toBe(false);
  });

  it('remains pending for display-only rates until serverEffectiveRatesPersisted is set', () => {
    const displayOnly: ResourceRow = {
      ...row,
      serverEffectiveRatesPersisted: false,
    };
    expect(
      liveWorkspacePending({ ...work, off: [displayOnly] }, baseline, null, db),
    ).toBe(true);
  });
});