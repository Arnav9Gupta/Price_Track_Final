import { describe, expect, it } from 'vitest';
import { attachPt5bCostTypeIds } from './liveAdditionalCostCatalog';
import { odcDefaults } from '../domain/odc';

describe('attachPt5bCostTypeIds', () => {
  const catalog = [
    {
      cost_type_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
      cost_code: 'PT5B_1',
      cost_item_name: 'Leadership Oversight',
      fixed_notes: 'Leadership hours/month',
      quantity: null,
      unit_cost: null,
      months: null,
      committed_total_cost: null,
      saved_by: null,
      saved_at: null,
    },
  ];

  it('maps preview Leadership Oversight label to PT5B_1 cost_type_id', () => {
    const staged = [{ ...odcDefaults()[0], quantity: '2', unitCost: '10', months: '3' }];
    const out = attachPt5bCostTypeIds(staged, catalog);
    expect(out[0].costTypeId).toBe('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');
  });
});