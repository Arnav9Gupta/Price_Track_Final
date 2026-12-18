import { useMemo, useState } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { ScenarioFlyout } from '../components/case/ScenarioFlyout';
import { AppDataProvider, type AppDataContextValue } from '../context/AppDataContext';
import { defaultUiState } from '../state/defaultUi';
import { seedMinimalCase } from '../test/seedMinimalCase';
import { odcDefaults } from '../domain/odc';
import type { AppDatabase } from '../domain/types';
import {
  filterScenarioHeaders,
  liveScenarioCatalogFromHeaders,
  parseScenarioHeaderList,
  scenarioListingFromCatalog,
} from './liveScenarioCatalog';
import { PT5A_DRAFT_ID, PT5A_CASE_ID, PT5A_SIX_SCENARIO_HEADERS } from './fixtures/pt5aScenarioHeaders.fixture';
import { reconcileScenarioCatalog, mergeScenarioViewIntoCatalog } from './liveScenarioSync';
import type { ApiScenarioView } from './apiTypes';

describe('PT5A six-record scenario GET contract', () => {
  it('parses direct JSON array and maps six active headers', () => {
    const parsed = parseScenarioHeaderList(PT5A_SIX_SCENARIO_HEADERS);
    expect(parsed).toHaveLength(6);
    const scoped = filterScenarioHeaders(parsed, { caseId: PT5A_CASE_ID, draftId: PT5A_DRAFT_ID });
    expect(scoped).toHaveLength(6);
    const catalog = liveScenarioCatalogFromHeaders(scoped);
    expect(catalog.headers).toHaveLength(6);
    const listing = scenarioListingFromCatalog(catalog);
    expect(listing.saved).toHaveLength(5);
    expect(listing.legacyBase?.scenarioName).toBe('example 2');
  });

  it('keeps headers when detail enrichment fails for one scenario', async () => {
    const catalog = liveScenarioCatalogFromHeaders(
      filterScenarioHeaders(PT5A_SIX_SCENARIO_HEADERS, { caseId: PT5A_CASE_ID, draftId: PT5A_DRAFT_ID }),
    );
    const enriched = await import('./liveScenarioCatalog').then((m) =>
      m.enrichScenarioCatalogViews(PT5A_CASE_ID, catalog, async (_caseId, scenarioId) => {
        if (scenarioId === 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2') {
          throw new Error('detail 503');
        }
        return { ...catalog.viewsById[scenarioId], revision: 'r'.repeat(64), stale: false };
      }),
    );
    expect(enriched.headers).toHaveLength(6);
    const listing = scenarioListingFromCatalog(enriched);
    expect(listing.saved.map((s) => s.scenarioName)).toEqual([
      'Scenario 4',
      'Scenario 5',
      'Scenario 6',
      'Scenario 7',
      'Scenario 8',
    ]);
  });

  it('does not resurrect deleted scenarios during reconcile', () => {
    const removedId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa9';
    const incoming = liveScenarioCatalogFromHeaders(
      filterScenarioHeaders(PT5A_SIX_SCENARIO_HEADERS.slice(1, 3), {
        caseId: PT5A_CASE_ID,
        draftId: PT5A_DRAFT_ID,
      }),
    );
    const prior = liveScenarioCatalogFromHeaders([
      {
        ...PT5A_SIX_SCENARIO_HEADERS[3],
        scenario_id: removedId,
        scenario_name: 'Scenario removed',
        deleted_at: '2026-01-07T00:00:00Z',
      },
    ]);
    const merged = reconcileScenarioCatalog(prior, incoming);
    expect(merged.headers.some((h) => h.scenario_id === removedId)).toBe(false);
    expect(merged.headers).toHaveLength(2);
  });

  it('renders five saved rows plus Current Draft from authoritative catalog state', async () => {
    const { c, v, work, user, db: seedDb } = seedMinimalCase();
    c.id = PT5A_CASE_ID;
    const initialCatalog = liveScenarioCatalogFromHeaders(
      filterScenarioHeaders(PT5A_SIX_SCENARIO_HEADERS, { caseId: PT5A_CASE_ID, draftId: PT5A_DRAFT_ID }),
    );

    function Harness() {
      const [db] = useState<AppDatabase>({ ...seedDb, cases: [{ ...c, id: PT5A_CASE_ID, vs: [v] }] });
      const [liveScenarioCatalog, setCatalog] = useState(initialCatalog);
      const saveScenarioCapture = async () => {
        const created: ApiScenarioView = {
          ...PT5A_SIX_SCENARIO_HEADERS[5],
          scenario_id: '99999999-9999-4999-8999-999999999999',
          scenario_name: 'Scenario 9',
          revision: 'e'.repeat(64),
          resources: [],
          additional_costs: [],
          last_modified_at: null,
          snapshot_contract: 'full-v1',
          financial_preview: null,
          financial_blockers: [],
          stored_result: {},
          current_draft_revision: '',
          stale: false,
        };
        setCatalog((prev) => mergeScenarioViewIntoCatalog(prev, created));
      };
      const value = useMemo<AppDataContextValue>(
        () => ({
          mode: 'live',
          db,
          ui: {
            ...defaultUiState(),
            uid: user.id,
            open: { id: PT5A_CASE_ID, v: v.n },
            work,
            scenarioOpen: { caseId: PT5A_CASE_ID },
            scenarioShown: { caseId: PT5A_CASE_ID, version: v.n, index: -2 },
            scenarioStagingWork: work,
            scenarioCompare: { caseId: PT5A_CASE_ID, version: v.n, from: 'current', to: 'current' },
          },
          user,
          persist: () => undefined,
          setUi: () => undefined,
          setDb: () => undefined,
          toast: () => undefined,
          resetAll: () => undefined,
          openCase: () => undefined,
          closeCase: () => undefined,
          pushNav: () => undefined,
          deckBack: () => undefined,
          ask: async () => 'n',
          resolveDialog: () => undefined,
          liveCaseBundle: {
            draftStatus: 'Editable',
            draftRevision: 'rev',
            workingDraftId: PT5A_DRAFT_ID,
            resourcesWritable: true,
            effectiveRatesWritable: true,
            logicalWorkingVersionNumber: v.n,
            scenarios: null,
            financial: {},
          } as AppDataContextValue['liveCaseBundle'],
          liveScenarioCatalog,
          liveScenarioCatalogCaseId: PT5A_CASE_ID,
          liveActions: {
            saveScenarioCapture,
            refreshScenarios: async () => undefined,
            compareScenariosApi: async () => undefined,
            reconcileStagedFinancial: async () => undefined,
          } as unknown as AppDataContextValue['liveActions'],
        }),
        [liveScenarioCatalog],
      );
      return (
        <AppDataProvider value={value}>
          <ScenarioFlyout onBack={() => undefined} />
        </AppDataProvider>
      );
    }

    render(<Harness />);
    for (const name of ['Scenario 4', 'Scenario 5', 'Scenario 6', 'Scenario 7', 'Scenario 8']) {
      expect(screen.getAllByText(name).length).toBeGreaterThan(0);
    }
    await userEvent.click(screen.getByRole('button', { name: 'Save Scenario' }));
    expect(screen.getAllByText('Scenario 9').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Scenario 4').length).toBeGreaterThan(0);
  });
});