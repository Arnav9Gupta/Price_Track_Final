import { describe, expect, it } from 'vitest';
import {
  assemblePricingVersions,
  buildVersionDropdownOptions,
  mapCapturedVersionState,
  resolveOpenVersionNumber,
} from './liveVersionLifecycle';
import { odcDefaults } from '../domain/odc';
import { latest } from '../domain/permissions';
import type { ApiPricingVersion } from './apiTypes';

describe('pricing version lifecycle', () => {
  it('keeps returned V1 current without phantom V2 when draft is locked', () => {
    const versions: ApiPricingVersion[] = [
      {
        version_id: 'v1',
        version_number: 1,
        version_status: 'Returned',
        approved_at: null,
        source_draft_id: null,
        captured_draft_revision: null,
      },
    ];
    const vs = assemblePricingVersions({
      versions,
      draftStatus: 'Locked',
      on: [],
      off: [],
      costs: [],
      financial: null,
    });
    expect(vs.length).toBe(1);
    expect(vs[0].n).toBe(1);
    expect(vs[0].state).toBe('Returned');
    expect(latest({ vs } as import('../domain/types').PricingCase).n).toBe(1);
  });

  it('appends editable V2 only after RevisedDraftCreated event', () => {
    const versions = [
      {
        version_id: 'v1',
        version_number: 1,
        version_status: 'Returned',
        approved_at: null,
        source_draft_id: null,
        captured_draft_revision: null,
      },
    ] as ApiPricingVersion[];
    const noEvent = assemblePricingVersions({
      versions,
      draftStatus: 'Editable',
      on: [],
      off: [],
      costs: [],
      financial: null,
    });
    expect(noEvent.map((v) => `${v.n}:${v.state}`)).toEqual(['1:Returned', '2:Draft']);
    const vs = assemblePricingVersions({
      versions,
      draftStatus: 'Editable',
      on: [],
      off: [],
      costs: [],
      financial: null,
      caseEvents: [
        {
          event_type: 'RevisedDraftCreated',
          details_json: JSON.stringify({ source_version_number: 1, logical_version_number: 2 }),
        },
      ],
    });
    expect(vs.map((v) => `${v.n}:${v.state}`)).toEqual(['1:Returned', '2:Draft']);
  });

  it('shows logical rework draft when server draft is editable after returned capture', () => {
    const vs = assemblePricingVersions({
      versions: [
        {
          version_number: 2,
          version_status: 'Returned',
        },
      ],
      draftStatus: 'Editable',
      on: [{ draft_resource_id: 'r1', role_ref: 'Analyst', people: '1', months: '12' } as never],
      off: [],
      costs: [],
      caseEvents: [],
    });
    expect(vs.map((row) => `${row.n}:${row.state}`)).toEqual(['2:Returned', '3:Draft']);
  });

  it('maps captured statuses for display', () => {
    expect(mapCapturedVersionState('Submitted')).toBe('Submitted');
    expect(mapCapturedVersionState('Provisional')).toBe('Draft');
  });

  it('hydrates working-draft resources onto in-progress Provisional V1', () => {
    const versions = [
      {
        version_id: 'v1',
        version_number: 1,
        version_status: 'Provisional',
        approved_at: null,
        source_draft_id: null,
        captured_draft_revision: null,
      },
    ] as ApiPricingVersion[];
    const vs = assemblePricingVersions({
      versions,
      draftStatus: 'Editable',
      on: [{ id: 'r1', cat: 'A', role: 'B', exp: '3–5 yrs', ppl: '1', mo: '1', bill: '100', covered: 'No', notes: '' }],
      off: [],
      costs: [],
      financial: null,
    });
    expect(vs).toHaveLength(1);
    expect(vs[0].n).toBe(1);
    expect(vs[0].on).toHaveLength(1);
    expect(vs[0].state).toBe('Working Draft');
  });

  it('labels Provisional cohabiting V1 as current draft in the dropdown', () => {
    const vs = [
      {
        n: 1,
        state: 'Working Draft',
        on: [],
        off: [],
        bench: 0,
        by: '—',
        ts: '',
        savedSig: null,
        savedRes: null,
        odc: odcDefaults(),
      },
    ];
    const opts = buildVersionDropdownOptions({ vs } as import('../domain/types').PricingCase, 1);
    expect(opts[0]?.isCurrentDraft).toBe(true);
    expect(opts[0]?.label).toContain('current draft');
  });

  it('opens logical working version instead of stale previous selection', () => {
    const assembled = [
      { n: 1, state: 'Working Draft' },
      { n: 2, state: 'Draft' },
    ] as import('../domain/types').Version[];
    const openN = resolveOpenVersionNumber({
      assembled,
      draftStatus: 'Editable',
      logicalWorkingVersionNumber: 1,
      previousOpenVersion: 2,
      preserveWorkingVersion: false,
    });
    expect(openN).toBe(1);
  });
});