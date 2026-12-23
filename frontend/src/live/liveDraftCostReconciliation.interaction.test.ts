import { describe, expect, it } from 'vitest';
import { draftCostMasterReconciliationNotice, listPersistedCostMasterDrift } from './liveDraftCostReconciliation';
import type { ResourceRow, WorkCopy } from '../domain/types';

const row = (over: Partial<ResourceRow>): ResourceRow => ({
  id: 'r1',
  cat: 'BI',
  role: 'Lead Analyst',
  exp: '10+ yrs',
  ppl: '1',
  mo: '12',
  bill: '100',
  covered: 'No',
  ...over,
});

const work = (on: ResourceRow[]): WorkCopy => ({ on, off: [], bench: null, odc: [] });

describe('draft cost master reconciliation', () => {
  it('detects persisted costs that differ from hydrated authoritative snapshot', () => {
    const drift = listPersistedCostMasterDrift(
      work([
        row({
          originalSavedCost: 120,
          rateSnapshot: { cost: 111.55, price: 150 },
        }),
      ]),
    );
    expect(drift).toHaveLength(1);
    expect(draftCostMasterReconciliationNotice(work(drift))?.includes('Save Draft')).toBe(true);
  });

  it('ignores aligned persisted and snapshot costs', () => {
    const none = listPersistedCostMasterDrift(
      work([row({ originalSavedCost: 111.55, rateSnapshot: { cost: 111.55, price: 150 } })]),
    );
    expect(none).toHaveLength(0);
  });
});