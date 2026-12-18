import type { AppDatabase, PricingCase, ScenarioEntry, WorkCopy } from '../domain/types';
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
import { ensureActiveWorkingVersionStub } from './liveVersionLifecycle';
import {
  enrichScenarioCatalogViews,
  filterScenarioHeaders,
  liveScenarioCatalogFromHeaders,
  parseScenarioHeaderList,
} from './liveScenarioCatalog';
import { logScenarioDiag, scenarioCatalogSummary, scenarioHeaderSummary } from './liveScenarioDiagnostics';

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

function stubViewFromScenarioEntry(entry: ScenarioEntry, caseId: string): ApiScenarioView {
  return {
    scenario_id: entry.apiScenarioId ?? entry.scenarioName ?? String(entry.scenarioId ?? ''),
    case_id: caseId,
    draft_id: '',
    scenario_name: entry.scenarioName ?? `Scenario ${entry.scenarioId ?? ''}`,
    scenario_kind: 'Saved',
    input_fingerprint: '',
    created_by: '',
    created_at: entry.created,
    captured_draft_revision: null,
    snapshot_contract_version: null,
    revision: entry.revision ?? '',
    resources: [],
    additional_costs: [],
    last_modified_at: null,
    snapshot_contract: entry.stale ? 'legacy-unverified' : 'full-v1',
    financial_preview: null,
    financial_blockers: entry.financialBlockers ?? [],
    stored_result: {
      total_cost: entry.result.cost != null ? String(entry.result.cost) : undefined,
      total_revenue: entry.result.rev != null ? String(entry.result.rev) : undefined,
      cm_pct: entry.result.cm != null ? String(entry.result.cm) : undefined,
    },
    current_draft_revision: '',
    deleted_at: null,
    stale: entry.stale ?? false,
  } as ApiScenarioView;
}

/** Rebuild an in-memory catalog from persisted version rows when bundle.scenarios was never loaded. */
export function scenarioCatalogFromVersionRows(
  caseId: string,
  entries: ScenarioEntry[] | undefined,
): LiveScenarioState {
  if (!entries?.length) return EMPTY_SCENARIO_STATE;
  const headers: ApiScenarioHeader[] = [];
  const viewsById: Record<string, ApiScenarioView> = {};
  for (const entry of entries) {
    if (!entry.apiScenarioId) continue;
    const view = stubViewFromScenarioEntry(entry, caseId);
    headers.push(headerFromView(view));
    viewsById[view.scenario_id] = view;
  }
  return {
    headers,
    viewsById,
    compare: null,
    compareKey: null,
    currentDraftEnginePreview: null,
  };
}

export function resolveScenarioCatalogFloor(
  db: AppDatabase,
  caseId: string,
  bundle: LiveCaseBundle | null | undefined,
  openVersion?: number | null,
  authoritativeCatalog?: LiveScenarioState | null,
): LiveScenarioState {
  if (authoritativeCatalog?.headers?.length) return authoritativeCatalog;
  const fromBundle = bundle?.scenarios;
  if (fromBundle?.headers?.length) return fromBundle;
  const mergeV = resolveScenarioMergeVersion(db, caseId, bundle, openVersion);
  const c = findCase(db, caseId);
  const ver = c?.vs.find((x) => x.n === mergeV) ?? (c ? latest(c) : undefined);
  return scenarioCatalogFromVersionRows(caseId, ver?.scenarios);
}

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
/** Union catalogs so lagging list GET responses cannot drop recently saved scenarios. */
export function reconcileScenarioCatalog(
  prior: LiveScenarioState | null | undefined,
  incoming: LiveScenarioState,
): LiveScenarioState {
  if (!prior?.headers?.length) return incoming;
  const headersById = new Map(incoming.headers.map((h) => [h.scenario_id, h]));
  const viewsById = { ...incoming.viewsById };
  for (const h of prior.headers) {
    if (h.deleted_at) continue;
    const incomingRow = headersById.get(h.scenario_id);
    if (incomingRow?.deleted_at) continue;
    if (!headersById.has(h.scenario_id)) {
      headersById.set(h.scenario_id, h);
    }
    if (!viewsById[h.scenario_id] && prior.viewsById[h.scenario_id]) {
      viewsById[h.scenario_id] = prior.viewsById[h.scenario_id];
    }
  }
  const headers = [...headersById.values()].sort(scenarioHeaderOrder);
  return {
    ...incoming,
    headers,
    viewsById,
  };
}

export function preserveScenarioFieldsOnHydrate(
  prior: PricingCase | undefined,
  hydrated: PricingCase,
): PricingCase {
  if (!prior || prior.id !== hydrated.id) return hydrated;
  const mergedVs = hydrated.vs.map((hVer) => {
    const pVer = prior.vs.find((x) => x.n === hVer.n);
    if (!pVer) return hVer;
    const keepScenarios = (pVer.scenarios?.length ?? 0) > (hVer.scenarios?.length ?? 0);
    return {
      ...hVer,
      ...(keepScenarios ? { scenarios: pVer.scenarios, scenarioNext: pVer.scenarioNext } : {}),
      scenarioBase: pVer.scenarioBase ?? hVer.scenarioBase,
      scenarioLegacyBase: pVer.scenarioLegacyBase ?? hVer.scenarioLegacyBase,
      baseScenarioMissing: pVer.baseScenarioMissing ?? hVer.baseScenarioMissing,
      baseScenarioDeleted: pVer.baseScenarioDeleted ?? hVer.baseScenarioDeleted,
      baseScenarioKind: pVer.scenarioBase ? pVer.baseScenarioKind ?? hVer.baseScenarioKind : hVer.baseScenarioKind,
    };
  });
  for (const pVer of prior.vs) {
    if (
      !mergedVs.some((v) => v.n === pVer.n) &&
      ((pVer.scenarios?.length ?? 0) > 0 || pVer.scenarioBase || pVer.scenarioLegacyBase)
    ) {
      mergedVs.push({ ...pVer });
    }
  }
  mergedVs.sort((a, b) => a.n - b.n);
  return { ...hydrated, vs: mergedVs };
}

export type ScenarioCatalogRefreshGuard = {
  begin: (caseId: string) => number;
  isLatest: (caseId: string, token: number) => boolean;
};

export function createScenarioCatalogRefreshGuard(): ScenarioCatalogRefreshGuard {
  const seqByCase = new Map<string, number>();
  return {
    begin(caseId: string) {
      const next = (seqByCase.get(caseId) ?? 0) + 1;
      seqByCase.set(caseId, next);
      return next;
    },
    isLatest(caseId: string, token: number) {
      return seqByCase.get(caseId) === token;
    },
  };
}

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
  bundleForMerge?: LiveCaseBundle | null,
) {
  const mergedCatalog: LiveScenarioState = {
    ...catalog,
    compare: preserveCompare ?? catalog.compare,
    compareKey: catalog.compareKey,
    currentDraftEnginePreview: preserveEnginePreview ?? catalog.currentDraftEnginePreview,
  };
  setDb((d) => mergeScenariosIntoCase(d, caseId, mergedCatalog, versionN, bundleForMerge));
  setBundle((b) =>
    b
      ? {
          ...b,
          scenarios: mergedCatalog,
        }
      : b,
  );
}

export async function fetchScenarioCatalog(
  caseId: string,
  opts?: { draftId?: string | null; onHeaders?: (catalog: LiveScenarioState) => void },
): Promise<LiveScenarioState> {
  const raw = await listScenarios(caseId);
  const parsed = parseScenarioHeaderList(raw);
  logScenarioDiag('scenario_catalog_received', {
    caseId,
    draftId: opts?.draftId ?? null,
    source: 'listScenarios',
    ...scenarioHeaderSummary(parsed),
  });
  const scoped = filterScenarioHeaders(parsed, { caseId, draftId: opts?.draftId });
  let catalog = liveScenarioCatalogFromHeaders(scoped);
  logScenarioDiag('scenario_catalog_mapped', {
    caseId,
    draftId: opts?.draftId ?? null,
    source: 'catalogFromHeaders',
    ...scenarioCatalogSummary(catalog),
  });
  opts?.onHeaders?.(catalog);
  catalog = await enrichScenarioCatalogViews(caseId, catalog, viewScenario);
  return catalog;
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
  bundle?: LiveCaseBundle | null,
): AppDatabase {
  const c = findCase(db, caseId);
  if (!c) return db;
  const mergeN =
    versionN ??
    resolveScenarioMergeVersion(db, caseId, bundle, undefined);
  let vs = [...c.vs];
  const logical =
    bundle?.logicalWorkingVersionNumber ?? bundle?.activeWorkingVersionNumber ?? mergeN ?? null;
  const status = (bundle?.draftStatus ?? '').trim();
  if (status === 'Editable' && typeof logical === 'number' && Number.isFinite(logical)) {
    const working = vs.find((row) => row.n === logical);
    vs = ensureActiveWorkingVersionStub(
      vs,
      logical,
      working?.on ?? latest({ ...c, vs }).on,
      working?.off ?? latest({ ...c, vs }).off,
      working?.odc ?? latest({ ...c, vs }).odc ?? [],
    );
  }
  const v =
    mergeN != null ? vs.find((x) => x.n === mergeN) ?? latest({ ...c, vs }) : latest({ ...c, vs });
  const baseHeader = state.headers.find((h) => h.scenario_kind === 'Base');
  const legacyHeader = state.headers.find((h) => h.scenario_kind === 'LegacyBase');
  const savedHeaders = state.headers.filter((h) => h.scenario_kind === 'Saved');
  const nextCase: PricingCase = { ...c, vs };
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
  else nextCase.vs.push(version);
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