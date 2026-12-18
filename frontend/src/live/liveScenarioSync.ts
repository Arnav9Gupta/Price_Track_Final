import type { AppDatabase, PricingCase, WorkCopy } from '../domain/types';
import type { LiveCaseBundle, LiveScenarioState } from '../context/AppDataContext';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import { activeWorkingVersionNumber } from '../domain/permissions';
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

export const EMPTY_SCENARIO_STATE: LiveScenarioState = {
  headers: [],
  viewsById: {},
  compare: null,
  compareKey: null,
  currentDraftEnginePreview: null,
};

export function resolveScenarioMergeVersion(
  db: AppDatabase,
  caseId: string,
  bundle: LiveCaseBundle | null | undefined,
  openVersion?: number | null,
): number | undefined {
  const c = findCase(db, caseId);
  if (!c) return openVersion ?? undefined;
  const working = activeWorkingVersionNumber(c, bundle);
  return working ?? openVersion ?? latest(c).n;
}

function headerFromView(view: ApiScenarioView): ApiScenarioHeader {
  return {
    scenario_id: view.scenario_id,
    case_id: view.case_id,
    draft_id: view.draft_id,
    scenario_name: view.scenario_name,
    scenario_kind: view.scenario_kind,
    input_fingerprint: view.input_fingerprint,
    created_by: view.created_by,
    created_at: view.created_at,
    deleted_at: view.deleted_at ?? null,
    captured_draft_revision: view.captured_draft_revision,
    snapshot_contract_version: view.snapshot_contract_version,
  };
}

function scenarioHeaderOrder(a: ApiScenarioHeader, b: ApiScenarioHeader): number {
  const rank = (h: ApiScenarioHeader) =>
    h.scenario_kind === 'LegacyBase' ? 0 : h.scenario_kind === 'Base' ? 1 : 2;
  const dr = rank(a) - rank(b);
  if (dr !== 0) return dr;
  const at = String(a.created_at ?? '');
  const bt = String(b.created_at ?? '');
  if (at !== bt) return at < bt ? -1 : 1;
  return String(a.scenario_id).localeCompare(String(b.scenario_id));
}

/** Merge one authoritative scenario view into an in-memory catalog (immediate post-create UI). */
export function mergeScenarioViewIntoCatalog(
  catalog: LiveScenarioState,
  view: ApiScenarioView,
): LiveScenarioState {
  const header = headerFromView(view);
  const headers = [
    ...catalog.headers.filter((h) => h.scenario_id !== header.scenario_id),
    header,
  ].sort(scenarioHeaderOrder);
  return {
    ...catalog,
    headers,
    viewsById: { ...catalog.viewsById, [view.scenario_id]: view },
  };
}

export function applyScenarioCatalogToState(
  setDb: (fn: (d: AppDatabase) => AppDatabase) => void,
  setBundle: (fn: (b: LiveCaseBundle | null) => LiveCaseBundle | null) => void,
  caseId: string,
  catalog: LiveScenarioState,
  versionN: number | undefined,
  preserveCompare?: LiveScenarioState['compare'],
  preserveEnginePreview?: LiveScenarioState['currentDraftEnginePreview'],
) {
  const mergedCatalog: LiveScenarioState = {
    ...catalog,
    compare: preserveCompare ?? catalog.compare,
    compareKey: catalog.compareKey,
    currentDraftEnginePreview: preserveEnginePreview ?? catalog.currentDraftEnginePreview,
  };
  setDb((d) => mergeScenariosIntoCase(d, caseId, mergedCatalog, versionN));
  setBundle((b) =>
    b
      ? {
          ...b,
          scenarios: mergedCatalog,
        }
      : b,
  );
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