import type { ScenarioEntry } from '../domain/types';
import { LiveApiError } from '../services/liveApiAdapter';
import type { ApiScenarioHeader } from './apiTypes';
import { displayScenarioLabel } from './liveScenarioNaming';

export type DuplicateScenarioConflict = {
  code: 'DUPLICATE_SCENARIO_INPUTS';
  scenario_id: string;
};

function detailFromMessage(message: string): unknown {
  try {
    return JSON.parse(message);
  } catch {
    return message;
  }
}

function asDuplicateConflict(detail: unknown): DuplicateScenarioConflict | null {
  if (!detail || typeof detail !== 'object') return null;
  const row = detail as Record<string, unknown>;
  if (row.code !== 'DUPLICATE_SCENARIO_INPUTS') return null;
  if (typeof row.scenario_id !== 'string' || !row.scenario_id.trim()) return null;
  return { code: 'DUPLICATE_SCENARIO_INPUTS', scenario_id: row.scenario_id };
}

export function parseDuplicateScenarioConflict(error: unknown): DuplicateScenarioConflict | null {
  if (!(error instanceof LiveApiError) || error.status !== 409) return null;
  return asDuplicateConflict(error.detail) ?? asDuplicateConflict(detailFromMessage(error.message));
}

export function resolveScenarioDisplayName(
  scenarioId: string,
  headers: ApiScenarioHeader[],
  entries: ScenarioEntry[] | undefined,
): string {
  const key = scenarioId.toLowerCase();
  const header = headers.find((h) => h.scenario_id.toLowerCase() === key);
  if (header?.scenario_name?.trim()) return header.scenario_name.trim();
  const entry = entries?.find((s) => s.apiScenarioId?.toLowerCase() === key);
  if (entry) return displayScenarioLabel(entry.scenarioName, entry.scenarioId ?? 0);
  return 'an existing saved scenario';
}

export function duplicateScenarioUserMessage(
  conflict: DuplicateScenarioConflict,
  headers: ApiScenarioHeader[],
  entries: ScenarioEntry[] | undefined,
): string {
  const label = resolveScenarioDisplayName(conflict.scenario_id, headers, entries);
  return `This pricing scenario already exists as ${label}. Change the assumptions to create a different scenario.`;
}