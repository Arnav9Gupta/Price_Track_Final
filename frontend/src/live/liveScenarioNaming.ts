import type { ApiScenarioHeader } from './apiTypes';

const SCENARIO_NAME = /^Scenario\s+(\d+)$/i;

export function parseScenarioDisplayNumber(scenarioName: string | null | undefined, fallback: number): number {
  const m = SCENARIO_NAME.exec((scenarioName ?? '').trim());
  return m ? Number(m[1]) : fallback;
}

export function displayScenarioLabel(scenarioName: string | null | undefined, displayId: number): string {
  const trimmed = (scenarioName ?? '').trim();
  return trimmed || `Scenario ${displayId}`;
}

export function nextScenarioName(headers: ApiScenarioHeader[]): string {
  const nums = headers
    .filter((h) => h.scenario_kind === 'Saved')
    .map((h) => parseScenarioDisplayNumber(h.scenario_name, 0))
    .filter((n) => n > 0);
  const next = nums.length ? Math.max(...nums) + 1 : 1;
  return `Scenario ${next}`;
}