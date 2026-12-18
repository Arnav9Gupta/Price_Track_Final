import type { AppDatabase, PricingCase, WorkCopy } from '../domain/types';
import type { LiveScenarioState } from '../context/AppDataContext';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import {
  compareScenarios,
  createScenario,
  applyScenario as putApplyScenario,
  deleteScenario as apiDeleteScenario,
  listScenarios,
  viewScenario,
} from '../services/liveApiAdapter';
import { scenarioViewToEntry } from './liveScenarioMappers';
import { parseScenarioDisplayNumber } from './liveScenarioNaming';
import { findCase } from '../preview/previewActions';
import { latest } from '../domain/permissions';

function stubScenarioView(header: ApiScenarioHeader): ApiScenarioView {
  return {
    ...header,
    revision: '',
    resources: [],
    additional_costs: [],
    last_modified_at: null,
    snapshot_contract: 'legacy-unverified',
    financial_preview: null,
    financial_blockers: [],
    stored_result: {},
    current_draft_revision: '',
    stale: true,
  } as ApiScenarioView;
}

export async function fetchScenarioCatalog(caseId: string): Promise<LiveScenarioState> {
  const headers = (await listScenarios(caseId)) as ApiScenarioHeader[];
  const viewsById: Record<string, ApiScenarioView> = {};
  await Promise.all(
    headers.map(async (h) => {
      try {
        viewsById[h.scenario_id] = (await viewScenario(caseId, h.scenario_id)) as ApiScenarioView;
      } catch {
        viewsById[h.scenario_id] = stubScenarioView(h);
      }
    }),
  );
  return {
    headers,
    viewsById,
    compare: null,
    compareKey: null,
    currentDraftEnginePreview: null,
  };
}

export async function fetchCurrentDraftEnginePreview(
  caseId: string,
): Promise<Record<string, unknown> | null> {
  const compare = (await compareScenarios(caseId, 'current', 'current')) as {
    left?: { financial_preview?: Record<string, unknown> };
  };
  const fp = compare?.left?.financial_preview;
  return fp && typeof fp === 'object' ? fp : null;
}

export function mergeScenariosIntoCase(
  db: AppDatabase,
  caseId: string,
  state: LiveScenarioState,
  versionN?: number,
): AppDatabase {
  const c = findCase(db, caseId);
  if (!c) return db;
  const v =
    versionN != null ? c.vs.find((x) => x.n === versionN) ?? latest(c) : latest(c);
  const baseHeader = state.headers.find((h) => h.scenario_kind === 'Base');
  const legacyHeader = state.headers.find((h) => h.scenario_kind === 'LegacyBase');
  const savedHeaders = state.headers.filter((h) => h.scenario_kind === 'Saved');
  const nextCase: PricingCase = { ...c, vs: [...c.vs] };
  const idx = nextCase.vs.findIndex((x) => x.n === v.n);
  const version = { ...v };
  if (baseHeader && state.viewsById[baseHeader.scenario_id]) {
    version.scenarioBase = scenarioViewToEntry(state.viewsById[baseHeader.scenario_id], 0);
    version.baseScenarioDeleted = false;
    version.baseScenarioMissing = false;
    version.baseScenarioKind = 'Base';
  } else {
    version.scenarioBase = undefined;
    version.baseScenarioDeleted = false;
    version.baseScenarioMissing = !legacyHeader;
    version.baseScenarioKind = undefined;
  }
  if (legacyHeader && state.viewsById[legacyHeader.scenario_id]) {
    version.scenarioLegacyBase = scenarioViewToEntry(state.viewsById[legacyHeader.scenario_id], 0);
  } else {
    version.scenarioLegacyBase = undefined;
  }
  version.scenarios = savedHeaders.map((h, i) => {
    const view = state.viewsById[h.scenario_id];
    const displayId = parseScenarioDisplayNumber(h.scenario_name, i + 1);
    return view
      ? scenarioViewToEntry(view, displayId)
      : scenarioViewToEntry(
          {
            ...h,
            revision: '',
            resources: [],
            additional_costs: [],
            last_modified_at: null,
            snapshot_contract: 'legacy-unverified',
            financial_preview: null,
            financial_blockers: [],
            stored_result: {},
            current_draft_revision: '',
            stale: true,
          } as ApiScenarioView,
          displayId,
        );
  });
  version.scenarioNext = (version.scenarios?.length ?? 0) + 1;
  if (idx >= 0) nextCase.vs[idx] = version;
  return {
    ...db,
    cases: db.cases.map((row) => (row.id === caseId ? nextCase : row)),
  };
}

export async function runScenarioCompare(caseId: string, left: string, right: string) {
  return compareScenarios(caseId, left, right);
}

export async function runCreateScenario(
  caseId: string,
  body: Record<string, unknown>,
) {
  return createScenario(caseId, body);
}

export async function runApplyScenario(caseId: string, scenarioId: string, revision: string) {
  return putApplyScenario(caseId, scenarioId, revision);
}

export async function runDeleteScenario(caseId: string, scenarioId: string, revision: string) {
  return apiDeleteScenario(caseId, scenarioId, revision);
}

export function stagingCommittedWork(work: WorkCopy): WorkCopy {
  return work;
}