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