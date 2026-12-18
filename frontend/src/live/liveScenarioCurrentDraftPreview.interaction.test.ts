import { describe, expect, it } from 'vitest';
import { financialToResult } from './liveScenarioMappers';

describe('current draft engine preview', () => {
  it('derives listing totals from engine preview independent of compare selection', () => {
    const engine = {
      provisional_total_cost: 100,
      provisional_total_revenue: 200,
      provisional_overall_cm_pct: 0.5,
    };
    const summaryOnly = { provisional_total_cost: 50, provisional_total_revenue: 80, provisional_overall_cm_pct: 0.2 };
    const fromEngine = financialToResult(engine);
    const fromSummary = financialToResult(summaryOnly);
    expect(fromEngine.cost).toBe(100);
    expect(fromSummary.cost).toBe(50);
    expect(fromEngine.rev).toBe(200);
  });
});