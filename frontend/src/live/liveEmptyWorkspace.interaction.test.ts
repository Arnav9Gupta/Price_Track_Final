import { describe, expect, it } from 'vitest';
import { enrichCaseFromWorkspace, mapAdditionalCosts } from './liveMappers';
import type { ApiAdditionalCost, ApiResource } from './apiTypes';
import { liveOdcDefaults } from './liveOdc';

const emptyCaseBase = {
  id: 'case-1',
  prop: 'PT5A-2026-0001',
  opp: 'Demo Opp',
  status: 'Draft',
  acc: '—',
  bu: '—',
  cap: '—',
  model: '—',
  cur: 'USD',
  stage: '—',
  est: '—',
  cp: '—',
  bur: '—',
  src: 'API',
  vs: [],
  ev: [],
  quote: null,
  route: null,
};

describe('liveEmptyWorkspace', () => {
  it('hydrates zero onshore and offshore rows without injecting demo resources', () => {
    const on: ApiResource[] = [];
    const off: ApiResource[] = [];
    const enriched = enrichCaseFromWorkspace(emptyCaseBase as never, {
      on,
      off,
      costs: [],
      versions: [],
      financial: null,
      draftStatus: 'Editable',
    });
    const working = enriched.vs.find((v) => v.state === 'Working Draft' || v.state === 'Draft');
    expect(working?.on ?? []).toHaveLength(0);
    expect(working?.off ?? []).toHaveLength(0);
  });

  it('maps catalog-only additional costs with blank quantity, unit cost, and months', () => {
    const catalog: ApiAdditionalCost[] = [
      {
        cost_type_id: 'a',
        cost_code: 'PT5B_1',
        cost_item_name: 'Leadership Oversight',
        fixed_notes: 'Note 1',
        quantity: null,
        unit_cost: null,
        months: null,
      },
      {
        cost_type_id: 'b',
        cost_code: 'PT5B_2',
        cost_item_name: 'Cost Allocations',
        fixed_notes: 'Note 2',
        quantity: null,
        unit_cost: null,
        months: null,
      },
      {
        cost_type_id: 'c',
        cost_code: 'PT5B_3',
        cost_item_name: 'Organization-Wide Costs',
        fixed_notes: 'Note 3',
        quantity: null,
        unit_cost: null,
        months: null,
      },
      {
        cost_type_id: 'd',
        cost_code: 'PT5B_4',
        cost_item_name: 'Billing & Invoicing Costs',
        fixed_notes: 'Note 4',
        quantity: null,
        unit_cost: null,
        months: null,
      },
    ];
    const odc = mapAdditionalCosts(catalog);
    expect(odc).toHaveLength(4);
    for (const row of odc) {
      expect(row.quantity).toBe('');
      expect(row.unitCost).toBe('');
      expect(row.months).toBe('');
    }
    const defaults = liveOdcDefaults();
    expect(odc.map((r) => r.notes)).toEqual(defaults.map((r, i) => catalog[i]?.fixed_notes ?? r.notes));
  });
});