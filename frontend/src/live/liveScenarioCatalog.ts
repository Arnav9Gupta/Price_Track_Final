import type { LiveScenarioState } from '../context/AppDataContext';
import type { ScenarioEntry } from '../domain/types';
import type { ApiScenarioHeader, ApiScenarioView } from './apiTypes';
import { scenarioViewToEntry } from './liveScenarioMappers';
import { parseScenarioDisplayNumber } from './liveScenarioNaming';
const EMPTY: LiveScenarioState = {
  headers: [],
  viewsById: {},
  compare: null,
  compareKey: null,
  currentDraftEnginePreview: null,
};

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

/** GET /scenarios returns a direct JSON array of ScenarioHeader objects. */
export function parseScenarioHeaderList(value: unknown): ApiScenarioHeader[] {
  if (Array.isArray(value)) return value as ApiScenarioHeader[];
  if (value && typeof value === 'object') {
    const wrapped = value as { scenarios?: unknown; items?: unknown; data?: unknown };
    for (const key of ['scenarios', 'items', 'data'] as const) {
      if (Array.isArray(wrapped[key])) return wrapped[key] as ApiScenarioHeader[];
    }
  }
  return [];
}

export function filterScenarioHeaders(
  headers: ApiScenarioHeader[],
  opts?: { caseId?: string; draftId?: string | null },
): ApiScenarioHeader[] {
  return headers.filter((h) => {
    if (h.deleted_at) return false;
    if (opts?.caseId && h.case_id && h.case_id !== opts.caseId) return false;
    if (
      opts?.draftId &&
      h.draft_id &&
      h.draft_id !== opts.draftId &&
      h.scenario_kind !== 'Saved'
    ) {
      return false;
    }
    return true;
  });
}

export function stubScenarioViewFromHeader(header: ApiScenarioHeader): ApiScenarioView {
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

export function liveScenarioCatalogFromHeaders(headers: ApiScenarioHeader[]): LiveScenarioState {
  if (!headers.length) return EMPTY;
  const sorted = [...headers].sort(scenarioHeaderOrder);
  const viewsById: Record<string, ApiScenarioView> = {};
  for (const h of sorted) {
    viewsById[h.scenario_id] = stubScenarioViewFromHeader(h);
  }
  return {
    headers: sorted,
    viewsById,
    compare: null,
    compareKey: null,
    currentDraftEnginePreview: null,
  };
}

export type ScenarioListingSlice = {
  legacyBase: ScenarioEntry | null;
  base: ScenarioEntry | null;
  saved: ScenarioEntry[];
};

export function scenarioListingFromCatalog(
  catalog: LiveScenarioState | null | undefined,
): ScenarioListingSlice {
  if (!catalog?.headers?.length) {
    return { legacyBase: null, base: null, saved: [] };
  }
  const legacyHeader = catalog.headers.find((h) => h.scenario_kind === 'LegacyBase');
  const baseHeader = catalog.headers.find((h) => h.scenario_kind === 'Base');
  const savedHeaders = catalog.headers.filter((h) => h.scenario_kind === 'Saved');
  const entryFor = (h: ApiScenarioHeader, displayId: number): ScenarioEntry => {
    const view = catalog.viewsById[h.scenario_id] ?? stubScenarioViewFromHeader(h);
    return scenarioViewToEntry(view, displayId);
  };
  return {
    legacyBase: legacyHeader ? entryFor(legacyHeader, 0) : null,
    base: baseHeader ? entryFor(baseHeader, 0) : null,
    saved: savedHeaders.map((h, i) => entryFor(h, parseScenarioDisplayNumber(h.scenario_name, i + 1))),
  };
}

export async function enrichScenarioCatalogViews(
  caseId: string,
  catalog: LiveScenarioState,
  viewScenario: (caseId: string, scenarioId: string) => Promise<unknown>,
): Promise<LiveScenarioState> {
  const viewsById = { ...catalog.viewsById };
  await Promise.all(
    catalog.headers.map(async (h) => {
      try {
        viewsById[h.scenario_id] = (await viewScenario(caseId, h.scenario_id)) as ApiScenarioView;
      } catch {
        if (!viewsById[h.scenario_id]) {
          viewsById[h.scenario_id] = stubScenarioViewFromHeader(h);
        }
      }
    }),
  );
  return { ...catalog, viewsById };
}