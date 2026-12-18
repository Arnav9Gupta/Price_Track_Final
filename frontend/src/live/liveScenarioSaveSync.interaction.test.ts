import { describe, expect, it } from 'vitest';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import { resolveScenarioResult } from './liveScenarioMappers';
import {
  createScenarioCatalogRefreshGuard,
  EMPTY_SCENARIO_STATE,
  mergeScenarioViewIntoCatalog,
  mergeScenariosIntoCase,
  reconcileScenarioCatalog,
  preserveScenarioFieldsOnHydrate,
  resolveScenarioCatalogFloor,
  resolveScenarioMergeVersion,
  scenarioCatalogFromVersionRows,
} from './liveScenarioSync';
import type { AppDatabase, PricingCase, Version } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';

function savedView(id: string, name: string, totals: Record<string, string>): ApiScenarioView {
  return {
    scenario_id: id,
    case_id: 'case-1',
    draft_id: 'draft-1',
    scenario_name: name,
    scenario_kind: 'Saved',
    input_fingerprint: 'fp',
    created_by: 'user-1',
    created_at: '2026-01-02T00:00:00Z',
    captured_draft_revision: null,
    snapshot_contract_version: null,
    revision: 'r'.repeat(64),
    resources: [],
    additional_costs: [],
    last_modified_at: null,
    snapshot_contract: 'full-v1',
    financial_preview: null,
    financial_blockers: [],
    stored_result: totals,
    current_draft_revision: '',
    stale: false,
  };
}

describe('Save Scenario immediate catalog merge', () => {
  it('merges created scenario into catalog headers without full reload', () => {
    const catalog = mergeScenarioViewIntoCatalog(
      { headers: [], viewsById: {}, compare: null, compareKey: null, currentDraftEnginePreview: null },
      savedView('11111111-1111-1111-1111-111111111111', 'Scenario 1', {
        total_cost: '258884.0000',
        total_revenue: '437760.0000',
        cm_pct: '0.408617',
      }),
    );
    expect(catalog.headers).toHaveLength(1);
    expect(catalog.headers[0].scenario_name).toBe('Scenario 1');
    const entry = resolveScenarioResult(catalog.viewsById['11111111-1111-1111-1111-111111111111']);
    expect(entry.cost).toBe(258884);
    expect(entry.rev).toBe(437760);
    expect(entry.cm).toBeCloseTo(0.408617);
  });

  it('targets active working version for scenario merge', () => {
    const v1: Version = { n: 1, scenarios: [], state: 'Approved' } as Version;
    const v2: Version = { n: 2, scenarios: [], state: 'Working Draft' } as Version;
    const pc: PricingCase = { id: 'case-1', vs: [v1, v2] } as PricingCase;
    const db: AppDatabase = { cases: [pc], users: [] } as AppDatabase;
    const bundle: LiveCaseBundle = {
      draftStatus: 'Editable',
      logicalWorkingVersionNumber: 2,
    } as LiveCaseBundle;
    expect(resolveScenarioMergeVersion(db, 'case-1', bundle, 1)).toBe(2);
  });

  it('orders Scenario 1 before Scenario 2 in version scenarios', () => {
    const headers: ApiScenarioHeader[] = [
      {
        scenario_id: '22222222-2222-2222-2222-222222222222',
        case_id: 'case-1',
        draft_id: 'draft-1',
        scenario_name: 'Scenario 2',
        scenario_kind: 'Saved',
        input_fingerprint: 'fp2',
        created_by: 'u',
        created_at: '2026-01-03T00:00:00Z',
        captured_draft_revision: null,
        snapshot_contract_version: null,
      },
    ];
    const state = mergeScenarioViewIntoCatalog(
      {
        headers,
        viewsById: {
          '22222222-2222-2222-2222-222222222222': savedView(
            '22222222-2222-2222-2222-222222222222',
            'Scenario 2',
            {},
          ),
        },
        compare: null,
        compareKey: null,
        currentDraftEnginePreview: null,
      },
      savedView('11111111-1111-1111-1111-111111111111', 'Scenario 1', {
        total_cost: '1',
        total_revenue: '2',
        cm_pct: '0.1',
      }),
    );
    const version: Version = { n: 2, scenarios: [] } as Version;
    const db: AppDatabase = {
      cases: [{ id: 'case-1', vs: [version] } as PricingCase],
      users: [],
    } as AppDatabase;
    const next = mergeScenariosIntoCase(db, 'case-1', state, 2);
    const scenarios = next.cases[0].vs[0].scenarios ?? [];
    expect(scenarios).toHaveLength(2);
    expect(scenarios[0].scenarioName).toBe('Scenario 1');
    expect(scenarios[1].scenarioName).toBe('Scenario 2');
  });

  it('reconcile keeps confirmed scenarios when a lagging list response is empty', () => {
    const prior = mergeScenarioViewIntoCatalog(EMPTY_SCENARIO_STATE, savedView('a', 'Scenario 1', {}));
    const staleEmpty = {
      headers: [],
      viewsById: {},
      compare: null,
      compareKey: null,
      currentDraftEnginePreview: null,
    };
    const merged = reconcileScenarioCatalog(prior, staleEmpty);
    expect(merged.headers).toHaveLength(1);
    expect(merged.headers[0].scenario_name).toBe('Scenario 1');
  });

  it('ignores stale catalog refresh completion after a newer refresh starts', () => {
    const guard = createScenarioCatalogRefreshGuard();
    const t1 = guard.begin('case-1');
    const t2 = guard.begin('case-1');
    expect(guard.isLatest('case-1', t2)).toBe(true);
    expect(guard.isLatest('case-1', t1)).toBe(false);
  });

  it('merges scenarios onto logical working version when open version differs', () => {
    const v1: Version = { n: 1, scenarios: [], state: 'Approved' } as Version;
    const v2: Version = { n: 2, scenarios: [], state: 'Approved' } as Version;
    const v3: Version = { n: 3, scenarios: [], state: 'Working Draft', on: [], off: [], odc: [] } as Version;
    const pc: PricingCase = { id: 'case-1', vs: [v1, v2, v3] } as PricingCase;
    const db: AppDatabase = { cases: [pc], users: [] } as AppDatabase;
    const bundle: LiveCaseBundle = {
      draftStatus: 'Editable',
      logicalWorkingVersionNumber: 3,
    } as LiveCaseBundle;
    const state = mergeScenarioViewIntoCatalog(EMPTY_SCENARIO_STATE, savedView('s1', 'Scenario 1', {}));
    const next = mergeScenariosIntoCase(db, 'case-1', state, 3, bundle);
    const working = next.cases[0].vs.find((x) => x.n === 3);
    expect(working?.scenarios).toHaveLength(1);
    expect(working?.scenarios?.[0].scenarioName).toBe('Scenario 1');
    const historical = next.cases[0].vs.find((x) => x.n === 2);
    expect(historical?.scenarios ?? []).toHaveLength(0);
  });

  it('scenarioCatalogFloor reads saved rows from the working version when bundle.scenarios is null', () => {
    const version: Version = {
      n: 2,
      scenarios: [
        {
          scenarioId: 1,
          apiScenarioId: '11111111-1111-1111-1111-111111111111',
          scenarioName: 'Scenario 1',
          inputs: { on: [], off: [], bench: 0, odc: [], legacyODC: false, discount: 0, gm: null, gmSource: '' },
          result: { cost: 1, rev: 2, cm: 0.1, gm: null },
          created: '',
        },
      ],
    } as Version;
    const db: AppDatabase = {
      cases: [{ id: 'case-1', vs: [version] } as PricingCase],
      users: [],
    } as AppDatabase;
    const floor = resolveScenarioCatalogFloor(db, 'case-1', { scenarios: null } as LiveCaseBundle, 2);
    expect(floor.headers).toHaveLength(1);
    const rebuilt = scenarioCatalogFromVersionRows('case-1', version.scenarios);
    expect(rebuilt.headers[0].scenario_name).toBe('Scenario 1');
  });

  it('preserveScenarioFieldsOnHydrate keeps version scenarios across workspace reload', () => {
    const hydrated: PricingCase = {
      id: 'case-1',
      vs: [{ n: 2, scenarios: [], state: 'Working Draft' } as Version],
    } as PricingCase;
    const prior: PricingCase = {
      id: 'case-1',
      vs: [
        {
          n: 2,
          scenarios: [
            {
              scenarioId: 1,
              scenarioName: 'Scenario 1',
              inputs: { on: [], off: [], bench: 0, odc: [], legacyODC: false, discount: 0, gm: null, gmSource: '' },
              result: { cost: 1, rev: 2, cm: 0.1, gm: null },
              created: '',
            },
          ],
          state: 'Working Draft',
        } as Version,
      ],
    } as PricingCase;
    const next = preserveScenarioFieldsOnHydrate(prior, hydrated);
    expect(next.vs[0].scenarios).toHaveLength(1);
  });
});