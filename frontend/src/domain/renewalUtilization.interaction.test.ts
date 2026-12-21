import { describe, expect, it } from 'vitest';
import { computeUtilization, RENEWAL_WEEKLY_FTE_HOURS } from './renewalUtilization';

describe('computeUtilization', () => {
  it('reports data pending when hours are missing', () => {
    const view = computeUtilization({ contractedWeeklyHours: null, actualWeeklyHours: 360 });
    expect(view.status).toBe('unavailable');
    expect(view.statusLabel).toBe('Data pending');
  });

  it('rejects zero contracted hours', () => {
    const view = computeUtilization({ contractedWeeklyHours: 0, actualWeeklyHours: 100 });
    expect(view.status).toBe('invalid_contract');
    expect(view.utilizationPct).toBeNull();
  });

  it('detects overutilization and FTE equivalent', () => {
    const view = computeUtilization({ contractedWeeklyHours: 320, actualWeeklyHours: 360 });
    expect(view.status).toBe('overutilized');
    expect(view.extraHours).toBe(40);
    expect(view.extraResources).toBe(40 / RENEWAL_WEEKLY_FTE_HOURS);
    expect(view.utilizationPct).toBe(112.5);
  });

  it('detects exact utilization', () => {
    const view = computeUtilization({ contractedWeeklyHours: 240, actualWeeklyHours: 240 });
    expect(view.status).toBe('fully_utilized');
    expect(view.extraResources).toBe(0);
    expect(view.utilizationPct).toBe(100);
  });

  it('detects underutilization', () => {
    const view = computeUtilization({ contractedWeeklyHours: 200, actualWeeklyHours: 160 });
    expect(view.status).toBe('underutilized');
    expect(view.shortfallHours).toBe(40);
    expect(view.extraResources).toBeNull();
  });
});