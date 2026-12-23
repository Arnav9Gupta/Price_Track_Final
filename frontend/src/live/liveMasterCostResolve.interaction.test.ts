import { describe, expect, it, vi } from 'vitest';
import type { ResourceRow } from '../domain/types';
import {
  applyLiveMasterCostLookupResult,
  beginLiveMasterCostLookup,
  prepareRowForLiveClassificationEdit,
  resourceClassificationKey,
} from './liveMasterCostResolve';

vi.mock('../services/liveApiAdapter', () => ({
  fetchMasterCostRate: vi.fn(),
  liveApiErrorMessage: (e: unknown) => (e instanceof Error ? e.message : String(e)),
}));

const row: ResourceRow = {
  id: 'row-1',
  cat: 'BI',
  role: 'Lead Analyst',
  exp: '10+ yrs',
  ppl: '1',
  mo: '12',
  bill: '100',
  covered: 'No',
};

describe('liveMasterCostResolve stale protection', () => {
  it('clears cost when experience changes before lookup completes', () => {
    const cleared = prepareRowForLiveClassificationEdit('Onshore', row, 'exp');
    expect(cleared.rateSnapshot?.cost).toBeUndefined();
    expect(cleared.masterCostLookupState).toBe('loading');
  });

  it('ignores stale lookup when classification key changed', () => {
    const loading = beginLiveMasterCostLookup(row);
    const stale = applyLiveMasterCostLookupResult(
      loading,
      {
        caseId: 'case-a',
        side: 'Onshore',
        rowId: 'row-1',
        classificationKey: 'Onshore|BI|Lead Analyst|3-5 yrs',
        seq: loading.masterCostLookupSeq ?? 0,
        personaEpoch: 1,
      },
      {
        caseId: 'case-a',
        personaEpoch: 1,
        side: 'Onshore',
        rowId: 'row-1',
        classificationKey: resourceClassificationKey('Onshore', loading)!,
        seq: loading.masterCostLookupSeq ?? 0,
      },
      { kind: 'resolved', cost: 99 },
    );
    expect(stale).toBeNull();
  });

  it('applies matching lookup to row cost snapshot', () => {
    const loading = beginLiveMasterCostLookup(row);
    const key = resourceClassificationKey('Onshore', loading)!;
    const applied = applyLiveMasterCostLookupResult(
      loading,
      {
        caseId: 'case-a',
        side: 'Onshore',
        rowId: 'row-1',
        classificationKey: key,
        seq: loading.masterCostLookupSeq ?? 0,
        personaEpoch: 2,
      },
      {
        caseId: 'case-a',
        personaEpoch: 2,
        side: 'Onshore',
        rowId: 'row-1',
        classificationKey: key,
        seq: loading.masterCostLookupSeq ?? 0,
      },
      { kind: 'resolved', cost: 111.55 },
    );
    expect(applied?.rateSnapshot?.cost).toBe(111.55);
    expect(applied?.masterCostLookupState).toBe('resolved');
  });
});