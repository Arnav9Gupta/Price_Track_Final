import { describe, expect, it, vi } from 'vitest';
import { calcRow } from '../domain/calc';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';
import { refreshWorkspaceFinancialPreview } from './liveAdditionalCostsAfterSave';

const row = {
  id: 'a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '3',
  mo: '6',
  bill: '80',
  covered: 'Yes',
  notes: '',
  rateSnapshot: { cost: 50, price: 100 },
};

describe('workspace financial preview hours_per_month', () => {
  it('refreshWorkspaceFinancialPreview passes bundle hours and live mode to calculate body', async () => {
    const postFinancialCalculate = vi.fn().mockResolvedValue({ provisional_total_revenue: '253440' });
    const work = { on: [row], off: [], bench: 0, odc: [], legacyODC: false, legacyAdditionalCost: 0 };
    await refreshWorkspaceFinancialPreview(
      { postFinancialCalculate },
      'case-1',
      work,
      undefined,
      { hoursPerMonth: 176, live: true },
    );
    expect(postFinancialCalculate).toHaveBeenCalledOnce();
    const body = postFinancialCalculate.mock.calls[0][1] as Record<string, unknown>;
    expect(body.hours_per_month).toBe('176');
    expect(body.resources).toHaveLength(1);
    expect((body.resources as Record<string, unknown>[])[0]?.billability_pct).toBe('0.8');
  });

  it('omitting hours in buildFinancialCalculateBody matches backend draft fallback contract', () => {
    const body = buildFinancialCalculateBody(
      { on: [row], off: [], bench: 0, odc: [], legacyODC: false, legacyAdditionalCost: 0 },
      undefined,
      undefined,
      { live: true },
    );
    expect(body.hours_per_month).toBeUndefined();
  });

  it('176 hpm financial row matches chargeable unused capacity components', () => {
    const HPM = 176;
    const fin = calcRow('Onshore', row, undefined, 'live', { hoursPerMonth: HPM });
    expect(fin.err).toBeUndefined();
    expect(fin.rev).toBe(253440);
    expect(fin.cost).toBe(126720);
    expect(fin.unusedCost).toBeCloseTo(31680, 5);
    const available = 3 * 6 * HPM;
    expect(available * 0.8).toBe(2534.4);
    expect((available * 0.2 * 50)).toBe(31680);
  });
});