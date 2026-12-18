import { describe, expect, it } from 'vitest';
import {
  scenarioSnapshotApplyReady,
  userFacingScenarioBlocker,
  userFacingScenarioBlockers,
} from './liveScenarioUserMessages';

describe('scenario user-facing messages', () => {
  it('hides API endpoint strings from blockers', () => {
    expect(userFacingScenarioBlocker('Compare uses GET /scenarios/compare')).toBeNull();
  });

  it('maps legacy snapshot blockers to business language', () => {
    const mapped = userFacingScenarioBlockers([
      'Legacy/incomplete snapshot cannot be edited, applied or independently recalculated',
    ]);
    expect(mapped[0]).toContain('scenario contract');
  });

  it('drops UUID missing-rate blockers when a human rate message is present', () => {
    const mapped = userFacingScenarioBlockers([
      'Missing effective rates for resource 1a2b3c4d-0000-4000-8000-000000000001',
      'Offshore — Analytics Senior Analyst (3-5 yrs): Cost $/hr and Price $/hr are required.',
    ]);
    expect(mapped).toHaveLength(1);
    expect(mapped[0]).toContain('Senior Analyst');
    expect(mapped[0]).not.toContain('1a2b3c4d');
  });

  it('blocks apply readiness for legacy snapshots', () => {
    expect(
      scenarioSnapshotApplyReady({
        apiScenarioId: 'id',
        revision: 'rev',
        financialBlockers: ['Legacy/incomplete snapshot cannot be edited, applied or independently recalculated'],
      }),
    ).toBe(false);
  });
});