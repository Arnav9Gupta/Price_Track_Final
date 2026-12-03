/**
 * Lifecycle fixtures A–E for Additional Costs vs working draft (no proposal hardcoding).
 * Run: npx tsx src/live/liveLifecycleFixtures.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { enrichCaseFromWorkspace, mapDashboardCase } from './liveMappers';
import { captureResourceBaseline, preserveResourceBaselineOnOdcMerge, resourcesDirty } from './liveResourceBaseline';
import type { ApiPricingVersion } from './apiTypes';
import type { ResourceRow, WorkCopy } from '../domain/types';
import { latest } from '../domain/permissions';

const CASE_ID = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';

function resourceRow(id: string, rate: number): ResourceRow {
  return {
    id,
    cat: 'Analytics',
    role: 'Analyst',
    exp: '3-5 yrs',
    ppl: '1',
    mo: '6',
    bill: '100',
    covered: 'No',
    notes: '',
    demoRateInputs: { cost: rate, price: rate + 50 },
  };
}

type Fixture = {
  name: string;
  caseStatus: string;
  versions: ApiPricingVersion[];
};

const fixtures: Fixture[] = [
  { name: 'A Draft / no history', caseStatus: 'Draft', versions: [] },
  { name: 'B Submitted / V1', caseStatus: 'Submitted', versions: [{ version_id: 'v1', version_number: 1, version_status: 'Submitted', approved_at: null, source_draft_id: null, captured_draft_revision: null }] },
  { name: 'C Approved / V1', caseStatus: 'Approved', versions: [{ version_id: 'v1', version_number: 1, version_status: 'Approved', approved_at: '2026-01-01', source_draft_id: null, captured_draft_revision: null }] },
  {
    name: 'D Approved / V1+V2',
    caseStatus: 'Approved',
    versions: [
      { version_id: 'v2', version_number: 2, version_status: 'Approved', approved_at: '2026-02-01', source_draft_id: null, captured_draft_revision: null },
      { version_id: 'v1', version_number: 1, version_status: 'Submitted', approved_at: null, source_draft_id: null, captured_draft_revision: null },
    ],
  },
  { name: 'E Submitted / V1 (renewal cola card pattern)', caseStatus: 'Submitted', versions: [{ version_id: 'v1', version_number: 1, version_status: 'Submitted', approved_at: null, source_draft_id: null, captured_draft_revision: null }] },
];

for (const fx of fixtures) {
  const draftLocked = fx.caseStatus === 'Submitted' || fx.caseStatus === 'Approved';
  const expectedWorkingN = draftLocked
    ? Math.max(...fx.versions.map((v) => v.version_number!))
    : fx.versions.length
      ? Math.max(...fx.versions.map((v) => v.version_number!)) + 1
      : 1;

  const base = mapDashboardCase({
    case_id: CASE_ID,
    opportunity_id: '006TEST',
    proposal_number: 'PX',
    case_status: fx.caseStatus,
    created_by: CASE_ID,
    created_at: '2026-01-01T00:00:00Z',
  }, null, {
    case_id: CASE_ID,
    latest_version_number: fx.versions[0]?.version_number ?? null,
    latest_version_status: fx.versions[0]?.version_status ?? null,
    draft_status: fx.caseStatus === 'Submitted' || fx.caseStatus === 'Approved' ? 'Locked' : 'Editable',
    provisional_total_revenue: 100000,
    draft_updated_at: '2026-01-02T00:00:00Z',
    tech_coe_estimator: 'Tech',
    client_partner: 'CP',
    bu_head: 'BU',
    draft_vertical: 'Analytics',
    draft_currency_code: 'USD',
  });

  const on = resourceRow('11111111-1111-4111-8111-111111111111', 55);
  const off = resourceRow('22222222-2222-4222-8222-222222222222', 65);
  const edited: WorkCopy = {
    on: [{ ...on, demoRateInputs: { cost: 99, price: 149 } }],
    off: [off],
    bench: 0,
    odc: [{ item: 'Travel', quantity: '0', unitCost: '0', months: '0', notes: '', costTypeId: 'x' }],
    legacyODC: false,
    legacyAdditionalCost: 0,
  };
  const baseline = captureResourceBaseline(edited);
  assert.equal(resourcesDirty(edited, baseline), false);

  const dirtyRates: WorkCopy = {
    ...edited,
    on: [{ ...edited.on[0], demoRateInputs: { cost: 77, price: 127 } }],
  };
  assert.equal(resourcesDirty(dirtyRates, baseline), true, `${fx.name} resource dirty after rate edit`);

  const merged = preserveResourceBaselineOnOdcMerge(dirtyRates, baseline, [
    { item: 'Travel', quantity: '5', unitCost: '10', months: '1', notes: '', costTypeId: 'x' },
  ]);
  assert.equal(resourcesDirty(merged.work, merged.persistedResourceSig), true, `${fx.name} AC merge keeps resource dirty`);
  assert.equal(merged.persistedResourceSig, baseline, `${fx.name} baseline preserved`);

  const enriched = enrichCaseFromWorkspace(base, {
    on: [],
    off: [],
    costs: [],
    versions: fx.versions,
    financial: null,
    draftStatus: fx.caseStatus === 'Submitted' || fx.caseStatus === 'Approved' ? 'Locked' : 'Editable',
  });
  const working = latest(enriched);
  if (draftLocked) {
    assert.equal(enriched.vs.length, fx.versions.length, `${fx.name} locked draft — captured only`);
    assert.equal(working.n, expectedWorkingN, `${fx.name} latest captured version`);
  } else {
    assert.equal(enriched.vs.length, 1, `${fx.name} initial editable V1 only`);
    assert.equal(working.n, 1);
    assert.equal(working.state, 'Draft');
  }
}

console.log('liveLifecycleFixtures.selfcheck: ok (fixtures A–E; browser/SQL not run)');