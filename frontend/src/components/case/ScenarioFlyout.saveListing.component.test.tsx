import { useCallback, useMemo, useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { ScenarioFlyout } from './ScenarioFlyout';
import {
  AppDataProvider,
  type AppDataContextValue,
  type LiveCaseBundle,
} from '../../context/AppDataContext';
import { defaultUiState } from '../../state/defaultUi';
import { seedMinimalCase } from '../../test/seedMinimalCase';
import { odcDefaults } from '../../domain/odc';
import type { AppDatabase, ScenarioEntry } from '../../domain/types';
import {
  applyScenarioCatalogToState,
  mergeScenarioViewIntoCatalog,
  reconcileScenarioCatalog,
  resolveScenarioCatalogFloor,
  resolveScenarioMergeVersion,
  scenarioCatalogFromVersionRows,
} from '../../live/liveScenarioSync';
import type { ApiScenarioView } from '../../live/apiTypes';

function savedView(id: string, name: string): ApiScenarioView {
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
    stored_result: { total_cost: '100', total_revenue: '200', cm_pct: '0.5' },
    current_draft_revision: '',
    stale: false,
  };
}

function scenarioRow(name: string, id: number, apiId: string): ScenarioEntry {
  return {
    scenarioId: id,
    apiScenarioId: apiId,
    scenarioName: name,
    revision: 'r'.repeat(64),
    inputs: {
      on: [],
      off: [],
      bench: 0,
      odc: odcDefaults(),
      legacyODC: false,
      discount: 0,
      gm: null,
      gmSource: '',
    },
    result: { cost: 100, rev: 200, cm: 0.5, gm: null },
    created: '2026-01-01T00:00:00Z',
  };
}

function LiveScenarioHarness() {
  const { c, v, work, user, db: seedDb } = seedMinimalCase();
  const cWithExisting = {
    ...c,
    vs: [
      {
        ...v,
        scenarios: [scenarioRow('Scenario 1', 1, '11111111-1111-1111-1111-111111111111')],
        scenarioNext: 2,
      },
    ],
  };
  const [db, setDb] = useState<AppDatabase>({ ...seedDb, cases: [cWithExisting] });
  const [liveScenarioCatalog, setLiveScenarioCatalog] = useState(() =>
    scenarioCatalogFromVersionRows(cWithExisting.id, cWithExisting.vs[0].scenarios),
  );
  const [bundle, setBundle] = useState<LiveCaseBundle>({
    draftStatus: 'Editable',
    draftRevision: 'rev-a',
    resourcesWritable: true,
    effectiveRatesWritable: true,
    logicalWorkingVersionNumber: 2,
    activeWorkingVersionNumber: 2,
    scenarios: null,
    financial: { provisional_total_cost: 100, provisional_total_revenue: 200, provisional_overall_cm_pct: 0.5 },
  } as LiveCaseBundle);

  const saveScenarioCapture = useCallback(async () => {
    const caseId = cWithExisting.id;
    const mergeV = resolveScenarioMergeVersion(db, caseId, bundle, 2);
    const floor = resolveScenarioCatalogFloor(db, caseId, bundle, 2);
    const created = savedView('22222222-2222-2222-2222-222222222222', 'Scenario 2');
    const optimistic = mergeScenarioViewIntoCatalog(floor, created);
    setLiveScenarioCatalog(optimistic);
    applyScenarioCatalogToState(setDb, setBundle, caseId, optimistic, mergeV, null, null, bundle);
    const reconciled = reconcileScenarioCatalog(optimistic, {
      headers: [],
      viewsById: {},
      compare: null,
      compareKey: null,
      currentDraftEnginePreview: null,
    });
    setLiveScenarioCatalog(reconciled);
    applyScenarioCatalogToState(setDb, setBundle, caseId, reconciled, mergeV, null, null, bundle);
  }, [bundle, cWithExisting.id, db]);

  const value = useMemo<AppDataContextValue>(
    () => ({
      mode: 'live',
      db,
      ui: {
        ...defaultUiState(),
        uid: user.id,
        open: { id: cWithExisting.id, v: 2 },
        work,
        scenarioOpen: { caseId: cWithExisting.id },
        scenarioShown: { caseId: cWithExisting.id, version: 2, index: -2 },
        scenarioStagingWork: work,
        scenarioCompare: { caseId: cWithExisting.id, version: 2, from: 'current', to: 'current' },
      },
      user,
      persist: () => undefined,
      setUi: () => undefined,
      setDb,
      toast: () => undefined,
      resetAll: () => undefined,
      openCase: () => undefined,
      closeCase: () => undefined,
      pushNav: () => undefined,
      deckBack: () => undefined,
      ask: async () => 'n',
      resolveDialog: () => undefined,
      liveCaseBundle: bundle,
      liveScenarioCatalog,
      liveScenarioCatalogCaseId: cWithExisting.id,
      liveActions: {
        saveScenarioCapture,
        refreshScenarios: async () => undefined,
        compareScenariosApi: async () => undefined,
        reconcileStagedFinancial: async () => undefined,
      } as AppDataContextValue['liveActions'],
    }),
    [bundle, cWithExisting.id, db, liveScenarioCatalog, saveScenarioCapture, user, work],
  );

  return (
    <AppDataProvider value={value}>
      <ScenarioFlyout onBack={() => undefined} />
    </AppDataProvider>
  );
}

describe('ScenarioFlyout saved scenario listing (Live)', () => {
  it('shows existing and newly saved scenarios immediately after Save Scenario', async () => {
    render(<LiveScenarioHarness />);
    expect(screen.getAllByText('Scenario 1').length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole('button', { name: 'Save Scenario' }));
    expect(screen.getAllByText('Scenario 2').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Scenario 1').length).toBeGreaterThan(0);
  });
});