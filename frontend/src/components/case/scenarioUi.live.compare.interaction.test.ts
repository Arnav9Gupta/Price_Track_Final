import { describe, expect, it } from 'vitest';
import { liveScenarioComparisonRows } from './scenarioUi.live';
import { seedMinimalCase } from '../../test/seedMinimalCase';

describe('liveScenarioComparisonRows', () => {
  it('shows financial metrics when compare payload has values even if blockers were cleared server-side', () => {
    const { user, db } = seedMinimalCase();
    const rows = liveScenarioComparisonRows(
      {
        left: { resources: [{ people: 4, months: 6 }] },
        right: { resources: [{ people: 4, months: 6 }] },
        financial_differences: {
          provisional_total_cost: { left: 334658, right: 334658, difference: 0 },
          provisional_total_revenue: { left: 633623, right: 633623, difference: 0 },
          provisional_overall_cm_pct: { left: 0.47, right: 0.47, difference: 0 },
          saved_additional_cost: { left: 0, right: 0, difference: 0 },
        },
        comparison_blockers: [],
      },
      user,
      db,
      'live',
    );
    expect(rows.find((r) => r.label === 'Revenue')?.left).not.toBe('Unavailable');
    expect(rows.find((r) => r.label === 'Total Cost')?.left).toContain('334');
  });
});