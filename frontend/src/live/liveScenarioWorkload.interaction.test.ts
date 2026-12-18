import { describe, expect, it } from 'vitest';
import { liveScenarioComparisonRows } from '../components/case/scenarioUi.live';
import { seedMinimalCase } from '../test/seedMinimalCase';

describe('scenario compare workload metrics', () => {
  it('includes effort and longest duration from compare resources', () => {
    const { user, db } = seedMinimalCase();
    const rows = liveScenarioComparisonRows(
      {
        left: {
          resources: [{ people: 2, months: 6 }, { people: 1, months: 12 }],
        },
        right: {
          resources: [{ people: 2, months: 6 }, { people: 1, months: 10 }],
        },
        financial_differences: {
          provisional_total_cost: { left: 100, right: 110, difference: 10 },
          provisional_total_revenue: { left: 200, right: 220, difference: 20 },
          provisional_overall_cm_pct: { left: 0.5, right: 0.5, difference: 0 },
          saved_additional_cost: { left: 0, right: 0, difference: 0 },
        },
        comparison_blockers: [],
      },
      user,
      db,
      'live',
    );
    const effort = rows.find((r) => r.label === 'Effort – person-months');
    const longest = rows.find((r) => r.label === 'Longest duration – months');
    expect(effort?.left).toBe('24');
    expect(effort?.right).toBe('22');
    expect(effort?.diff).toContain('↓');
    expect(longest?.left).toBe('12');
    expect(longest?.right).toBe('10');
  });
});