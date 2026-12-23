import { describe, expect, it, vi } from 'vitest';
import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { rowToRateOnlyPatchPayload } from './liveResourcePayload';
import { workHasResolvableUnpersistedRates } from './liveResourceSync';

vi.mock('../services/liveApiAdapter', () => ({
  patchResource: vi.fn().mockResolvedValue({}),
}));

describe('Save Draft rate persistence contract', () => {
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
  };

  const work: WorkCopy = { on: [], off: [row], bench: 0, odc: [] };

  it('detects master-resolvable rates before Save Draft revision capture', () => {
    expect(workHasResolvableUnpersistedRates(work, db)).toBe(true);
  });

  it('builds rate-only patch payload without structural resource fields', () => {
    const body = rowToRateOnlyPatchPayload(row, 'Offshore', db);
    expect(body.effective_cost_rate).toBeUndefined();
    expect(body.effective_price_rate).toBe('46.2');
    expect(body.rate_currency).toBe('USD');
    expect(body).not.toHaveProperty('unused_capacity_covered');
    expect(body).not.toHaveProperty('people');
    expect(body).not.toHaveProperty('rate_source_ref');
  });

  it('invokes patchResource when persisting resolvable rates', async () => {
    const { patchResource } = await import('../services/liveApiAdapter');
    const { persistResolvableResourceRates } = await import('./liveResourceSync');
    await persistResolvableResourceRates('4cc647a8-0ff6-574e-9225-2d9235c1be11', work, db);
    expect(patchResource).toHaveBeenCalledTimes(1);
    const body = (patchResource as ReturnType<typeof vi.fn>).mock.calls[0]?.[2] as Record<
      string,
      unknown
    >;
    expect(body.effective_cost_rate).toBeUndefined();
    expect(body.effective_price_rate).toBe('46.2');
  });
});