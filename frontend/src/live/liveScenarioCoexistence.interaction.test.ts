import { describe, expect, it } from 'vitest';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import { mergeScenariosIntoCase } from './liveScenarioSync';
import type { AppDatabase, PricingCase, Version } from '../domain/types';

function header(kind: ApiScenarioHeader['scenario_kind'], id: string, name: string): ApiScenarioHeader {
  return {
    scenario_id: id,
    case_id: 'case-1',
    draft_id: 'draft-1',
    scenario_name: name,
    scenario_kind: kind,
    input_fingerprint: 'fp',
    created_by: 'user-1',
    created_at: '2026-01-01T00:00:00Z',
    captured_draft_revision: kind === 'Base' ? 'a'.repeat(64) : null,
    snapshot_contract_version: kind === 'Base' ? 1 : null,
  };
}

function view(h: ApiScenarioHeader): ApiScenarioView {
  return {
    ...h,
    revision: kindRevision(h),
    resources: [],
    additional_costs: [],
    last_modified_at: null,
    snapshot_contract: h.scenario_kind === 'Base' ? 'full-v1' : 'legacy-unverified',
    financial_preview: null,
    financial_blockers: h.scenario_kind === 'LegacyBase' ? ['Legacy/incomplete snapshot cannot be edited, applied or independently recalculated'] : [],
    stored_result: {},
    current_draft_revision: '',
    stale: h.scenario_kind !== 'Base',
  };
}

function kindRevision(h: ApiScenarioHeader): string {
  return h.scenario_kind === 'Base' ? 'b'.repeat(64) : '';
}

describe('LegacyBase and Base coexistence in live scenario merge', () => {
  it('keeps separate version slots for current Base and LegacyBase', () => {
    const legacyId = '550F74BD-00D1-5329-AD75-B9D782A06FFF';
    const baseId = '11111111-1111-1111-1111-111111111111';
    const legacyH = header('LegacyBase', legacyId, 'Base example 3');
    const baseH = header('Base', baseId, 'Base Scenario');
    const state = {
      headers: [legacyH, baseH, header('Saved', '22222222-2222-2222-2222-222222222222', 'Scenario 1')],
      viewsById: {
        [legacyId]: view(legacyH),
        [baseId]: view(baseH),
        '22222222-2222-2222-2222-222222222222': view(header('Saved', '22222222-2222-2222-2222-222222222222', 'Scenario 1')),
      },
      compare: null,
      compareKey: null,
      currentDraftEnginePreview: null,
    };
    const version: Version = { n: 1, scenarios: [], scenarioBase: undefined };
    const pc: PricingCase = { id: 'case-1', vs: [version] } as PricingCase;
    const db: AppDatabase = { cases: [pc], users: [] } as AppDatabase;
    const next = mergeScenariosIntoCase(db, 'case-1', state, 1);
    const v = next.cases[0].vs[0];
    expect(v.scenarioLegacyBase?.apiScenarioId).toBe(legacyId);
    expect(v.scenarioBase?.apiScenarioId).toBe(baseId);
    expect(v.baseScenarioMissing).toBe(false);
    expect(v.baseScenarioKind).toBe('Base');
  });
});