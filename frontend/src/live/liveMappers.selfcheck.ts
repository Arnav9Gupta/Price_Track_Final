/**
 * Offline mapper checks — run with: npx tsx src/live/liveMappers.selfcheck.ts
 * (from frontend directory; no SQL Server required)
 */
import assert from 'node:assert/strict';
import { enrichCaseFromWorkspace, mapDashboardCase, parseResourceList } from './liveMappers';
import { latest } from '../domain/permissions';
import type { ApiResource } from './apiTypes';

const onshore: ApiResource = {
  draft_resource_id: '11111111-1111-1111-1111-111111111111',
  draft_id: '22222222-2222-2222-2222-222222222222',
  delivery_side: 'Onshore',
  role_ref: 'Fictional Data Science',
  experience_snapshot: '3–5 yrs',
  location_type: 'Remote',
  people: '2',
  months: '6',
  billability_pct: '0.8',
  unused_capacity_covered: true,
  effective_cost_rate: null,
  effective_price_rate: '120',
  rate_currency: 'USD',
  notes: null,
};

const offshore: ApiResource = {
  ...onshore,
  draft_resource_id: '33333333-3333-3333-3333-333333333333',
  delivery_side: 'Offshore',
  role_ref: 'Fictional Data Engineering',
};

assert.equal(parseResourceList([onshore]).length, 1);
assert.equal(parseResourceList({ items: [onshore] }).length, 0);

const base = mapDashboardCase({
  case_id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
  opportunity_id: '006TEST',
  proposal_number: 'P-1',
  case_status: 'Draft',
  created_by: '00000000-0000-0000-0000-000000000001',
  created_at: '2026-01-01T00:00:00Z',
});

const enriched = enrichCaseFromWorkspace(base, {
  on: [onshore],
  off: [offshore],
  costs: [],
  versions: [{ version_id: 'v1', version_number: 1, version_status: 'Provisional', approved_at: null, source_draft_id: null, captured_draft_revision: null }],
  financial: null,
  draftStatus: 'Editable',
});

assert.equal(enriched.vs.length, 1, 'in-progress Provisional V1 carries working-draft resources');
const v = latest(enriched);
assert.equal(v.n, 1);
assert.equal(v.on.length, 1);
assert.equal(v.off.length, 1);
assert.equal(v.on[0].role, 'Fictional Data Science');
assert.equal(v.state, 'Draft');

const withCosts = enrichCaseFromWorkspace(base, {
  on: [onshore],
  off: [offshore],
  costs: [
    {
      cost_type_id: 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
      cost_code: 'PT5B_1',
      cost_item_name: 'Leadership Oversight',
      fixed_notes: 'Leadership hours/month',
      quantity: '2',
      unit_cost: '500',
      months: '6',
      committed_total_cost: '6000',
      saved_by: null,
      saved_at: null,
    },
  ],
  versions: [{ version_id: 'v1', version_number: 1, version_status: 'Approved', approved_at: null, source_draft_id: null, captured_draft_revision: null }],
  financial: null,
});
assert.equal(latest(withCosts).odc[0]?.costTypeId, 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee');
assert.equal(latest(withCosts).odc[0]?.quantity, '2');

console.log('liveMappers.selfcheck: ok');