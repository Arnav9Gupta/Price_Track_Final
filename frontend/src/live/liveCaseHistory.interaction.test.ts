import { describe, expect, it } from 'vitest';
import { mergeChronologicalHistory, rowsFromCaseEvents } from './liveCaseHistory';

describe('liveCaseHistory', () => {
  it('labels ScenarioSaved separately from applied', () => {
    const saved = rowsFromCaseEvents([
      { event_type: 'ScenarioSaved', occurred_at: '2026-01-01', actor_display_name: 'A', details_json: {} },
    ]);
    const applied = rowsFromCaseEvents([
      { event_type: 'ScenarioApplied', occurred_at: '2026-01-02', actor_display_name: 'A', details_json: {} },
    ]);
    expect(saved[0].txt).toBe('Scenario saved');
    expect(applied[0].txt).toBe('Scenario applied and committed');
  });

  it('renders approval submit and route init from one persisted event', () => {
    const rows = rowsFromCaseEvents([
      {
        event_type: 'ApprovalSubmitted',
        occurred_at: '2026-03-01T12:00:00Z',
        actor_display_name: 'Tech',
        details_json: { version_number: 1, workflow_status: 'Submitted for BU Approval', initial_route: true },
      },
    ]);
    expect(rows.some((r) => r.txt === 'Pricing version submitted')).toBe(true);
    expect(rows.some((r) => r.txt === 'Approval route initialized')).toBe(true);
  });

  it('orders chronologically newest first', () => {
    const merged = mergeChronologicalHistory(
      [{ ts: '2026-01-01', who: 'a', type: 'X', txt: 'old' }],
      [{ ts: '2026-02-01', who: 'b', type: 'Y', txt: 'new' }],
    );
    expect(merged[0].txt).toBe('new');
  });
});