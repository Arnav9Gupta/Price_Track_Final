import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { AppDatabase, ResourceRow, WorkCopy } from '../domain/types';
import { LiveWorkspaceSaveError, saveLiveWorkspaceDraft } from './liveWorkspaceSave';

const createResource = vi.fn();
const patchResource = vi.fn();
const fetchDraftRevision = vi.fn();

vi.mock('../services/liveApiAdapter', () => ({
  createResource: (...args: unknown[]) => createResource(...args),
  patchResource: (...args: unknown[]) => patchResource(...args),
  deleteResource: vi.fn(),
  fetchDraftRevision: (...args: unknown[]) => fetchDraftRevision(...args),
  putAdditionalCosts: vi.fn(),
  postDraftReopen: vi.fn(),
}));

describe('Save Draft mixed existing + new resource', () => {
  const db = {
    cases: [],
    users: [],
    costMasterConfigured: true,
    costMaster: {
      'Offshore|Analytics|Senior Analyst|3-5 yrs': { cost: 22, price: 46.2, by: 'Pricing Master', ts: '' },
      'Offshore|BI|Lead Analyst|3-5 yrs': { cost: 52, price: 98, by: 'Pricing Master', ts: '' },
    },
  } as AppDatabase;

  const existing: ResourceRow = {
    id: 'a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d',
    cat: 'Analytics',
    role: 'Senior Analyst',
    exp: '3-5 yrs',
    ppl: '4',
    mo: '6',
    bill: '100',
    covered: 'No',
    notes: '',
    rateSnapshot: { cost: 22, price: 46.2 },
    serverEffectiveRatesPersisted: true,
  };

  const createdId = 'b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e';

  beforeEach(() => {
    createResource.mockReset();
    patchResource.mockReset();
    fetchDraftRevision.mockReset();
    fetchDraftRevision.mockResolvedValue({ current_revision: 'rev-1' });
    patchResource.mockResolvedValue({});
    createResource.mockResolvedValue({ draft_resource_id: createdId });
  });

  it('POSTs the new row and PATCHes existing rows once', async () => {
    const { syncResourceWork } = await import('./liveResourceSync');
    const fresh: ResourceRow = {
      id: 'local-new-row',
      cat: 'BI',
      role: 'Lead Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
      rateSnapshot: { cost: 52, price: 98 },
    };
    const work: WorkCopy = { on: [], off: [existing, fresh], bench: 0, odc: [] };
    await syncResourceWork('case-1', work, db);
    expect(patchResource).toHaveBeenCalledTimes(1);
    expect(createResource).toHaveBeenCalledTimes(1);
    expect(createResource.mock.calls[0][1]).not.toHaveProperty('rate_source_ref');
    expect(fresh.id).toBe(createdId);
  });

  it('retries after a failed create do not POST again once the server id is stamped', async () => {
    const { syncResourceWork } = await import('./liveResourceSync');
    const fresh: ResourceRow = {
      id: 'local-new-row',
      cat: 'BI',
      role: 'Lead Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
      rateSnapshot: { cost: 52, price: 98 },
    };
    const work: WorkCopy = { on: [], off: [{ ...existing }, fresh], bench: 0, odc: [] };
    await syncResourceWork('case-1', work, db);
    await syncResourceWork('case-1', work, db);
    expect(createResource).toHaveBeenCalledTimes(1);
    expect(patchResource).toHaveBeenCalledTimes(3);
  });

  it('failed resource create does not report a successful workspace save', async () => {
    createResource.mockRejectedValue(new Error('Resource database operation unavailable'));
    const fresh: ResourceRow = {
      id: 'local-new-row',
      cat: 'BI',
      role: 'Lead Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
      rateSnapshot: { cost: 52, price: 98 },
    };
    await expect(
      saveLiveWorkspaceDraft(
        'case-1',
        { on: [], off: [{ ...existing }, fresh], bench: 0, odc: [] },
        [],
        { saveResources: true, saveAdditionalCosts: false },
        [],
        db,
      ),
    ).rejects.toMatchObject({
      name: 'LiveWorkspaceSaveError',
      resourcesSaved: false,
    } satisfies Partial<LiveWorkspaceSaveError>);
  });

  it('rate-only PATCH omits unused_capacity_covered', async () => {
    const { persistResolvableResourceRates } = await import('./liveResourceSync');
    const { rowToRateOnlyPatchPayload } = await import('./liveResourcePayload');
    const nullRates: ResourceRow = {
      ...existing,
      serverEffectiveRatesPersisted: false,
      covered: 'Yes',
    };
    const body = rowToRateOnlyPatchPayload(nullRates, 'Offshore', db);
    expect(body).not.toHaveProperty('unused_capacity_covered');
    expect(body).not.toHaveProperty('people');
    await persistResolvableResourceRates('case-1', { on: [], off: [nullRates], bench: 0, odc: [] }, db);
    expect(patchResource).toHaveBeenCalledTimes(1);
    expect(patchResource.mock.calls[0][2]).not.toHaveProperty('unused_capacity_covered');
  });
});
