import type { ApiScenarioHeader } from './apiTypes';
import type { LiveScenarioState } from '../context/AppDataContext';

type ScenarioDiagEvent =
  | 'scenario_save_response'
  | 'scenario_catalog_received'
  | 'scenario_catalog_mapped'
  | 'scenario_catalog_committed'
  | 'scenario_hydrate_start'
  | 'scenario_hydrate_complete'
  | 'scenario_listing_render';

export type ScenarioDiagPayload = {
  caseId?: string | null;
  draftId?: string | null;
  selectedVersion?: number | null;
  logicalWorkingVersion?: number | null;
  scenarioCount?: number;
  scenarioIds?: string[];
  scenarioNames?: string[];
  requestSeq?: number;
  source?: string;
};

function isDevLive(): boolean {
  return typeof import.meta !== 'undefined' && Boolean(import.meta.env?.DEV) && __LIVE_MODE__;
}

export function scenarioHeaderSummary(headers: ApiScenarioHeader[]): Pick<ScenarioDiagPayload, 'scenarioCount' | 'scenarioIds' | 'scenarioNames'> {
  const active = headers.filter((h) => !h.deleted_at);
  return {
    scenarioCount: active.length,
    scenarioIds: active.map((h) => h.scenario_id),
    scenarioNames: active.map((h) => h.scenario_name),
  };
}

export function scenarioCatalogSummary(
  catalog: LiveScenarioState | null | undefined,
): Pick<ScenarioDiagPayload, 'scenarioCount' | 'scenarioIds' | 'scenarioNames'> {
  if (!catalog?.headers?.length) return { scenarioCount: 0, scenarioIds: [], scenarioNames: [] };
  return scenarioHeaderSummary(catalog.headers);
}

export function logScenarioDiag(event: ScenarioDiagEvent, payload: ScenarioDiagPayload): void {
  if (!isDevLive()) return;
  console.info('[price-track-scenario]', event, payload);
}