import { describe, expect, it } from 'vitest';
import { calcRow } from '../domain/calc';
import { deriveUtilizationMetrics } from '../domain/resourceUtilization';
import { extractScenarioStoredHours, extractVersionSnapshotHours } from './liveWorkingHours';
import { scenarioViewToEntry, workFromScenarioView } from './liveScenarioMappers';
import { rowToCreatePayload } from './liveResourcePayload';
import type { ApiScenarioView } from './apiTypes';

describe('liveWorkingHours captured assumptions', () => {
  it('reads hours_per_month from scenario stored_result', () => {
    expect(extractScenarioStoredHours({ hours_per_month: 160 })).toBe(160);
    expect(extractScenarioStoredHours({ hours_per_month: '176' })).toBe(176);
    expect(extractScenarioStoredHours({})).toBeNull();
  });

  it('maps scenario view to entry with captured hours independent of working draft', () => {
    const view = {
      scenario_id: 's1',
      scenario_name: 'Scenario 1',
      created_at: '2026-01-01',
      revision: 'rev',
      resources: [
        {
          delivery_side: 'Onshore',
          people: 3,
          months: 6,
          billability_pct: 0.8,
          category_snapshot: 'Analytics',
          role_ref: 'Analyst',
          experience_snapshot: '3-5 yrs',
          unused_capacity_covered: false,
          draft_resource_id: 'r1',
        },
      ],
      additional_costs: [],
      stored_result: { hours_per_month: 160, total_cost: 1, total_revenue: 2, cm_pct: 0.1 },
      financial_preview: null,
      financial_blockers: [],
      snapshot_contract: 'full-v1',
      current_draft_revision: 'd1',
      stale: false,
    } as unknown as ApiScenarioView;
    const entry = scenarioViewToEntry(view, 1);
    expect(entry.inputs.hoursPerMonth).toBe(160);
    const work = workFromScenarioView(view);
    expect(work.capturedHoursPerMonth).toBe(160);
    const metrics = deriveUtilizationMetrics({ ppl: 3, mo: 6, bill: '80' }, 160);
    expect(metrics.hoursUsed).toBe(2304);
    expect(metrics.unusedHours).toBe(576);
    const metricsDraft176 = deriveUtilizationMetrics({ ppl: 3, mo: 6, bill: '80' }, 176);
    expect(metricsDraft176.hoursUsed).toBe(2534.4);
    expect(metrics.hoursUsed).not.toBe(metricsDraft176.hoursUsed);
  });

  it('extracts version snapshot hours from pricing_version assumptions', () => {
    const h = extractVersionSnapshotHours({
      version_number: 1,
      version_status: 'Approved',
      version_id: 'v1',
      assumptions: { hours_per_month: 168 },
      resources: [],
    });
    expect(h).toBe(168);
  });

  it('returns null derived hours when captured assumption missing', () => {
    const m = deriveUtilizationMetrics({ ppl: 3, mo: 6, bill: '80' }, null);
    expect(m.hoursUsed).toBeNull();
    expect(m.unusedHours).toBeNull();
    expect(m.utilizationPct).toBe(80);
  });
});

describe('fractional FTE financial completeness', () => {
  const row = {
    id: 'r1',
    cat: 'Analytics',
    role: 'Analyst',
    exp: '3-5 yrs',
    ppl: '0.5',
    mo: '6',
    bill: '80',
    covered: 'No',
    rateSnapshot: { cost: 40, price: 80 },
  };

  it('calculates effort and financials for fractional people', () => {
    const m = deriveUtilizationMetrics(row, 160);
    expect(m.available).toBe(480);
    expect(m.hoursUsed).toBe(384);
    expect(m.unusedHours).toBe(96);
    const fin = calcRow('Onshore', row, undefined, undefined, { hoursPerMonth: 160 });
    expect(fin.err).toBeUndefined();
    expect(fin.cost).toBe(384 * 40);
    expect(fin.rev).toBe(384 * 80);
  });

  it('serializes fractional people in Save Draft payload', () => {
    const payload = rowToCreatePayload(row, 'Onshore');
    expect(payload.people).toBe('0.5');
    expect(payload.billability_pct).toBe('0.8');
  });
});