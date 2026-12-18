import type { ScenarioEntry, Version } from '../domain/types';

export function scenarioCompareOptionValue(s: ScenarioEntry): string {
  if (s.apiScenarioId) return s.apiScenarioId;
  return 's' + (s.scenarioId ?? 0);
}

export function validScenarioCompareKeys(v: Version, hasBase: boolean): Set<string> {
  const keys = new Set<string>(['current']);
  if (hasBase) keys.add('base');
  const legacy = v.scenarioLegacyBase;
  if (legacy?.apiScenarioId) keys.add(legacy.apiScenarioId);
  for (const s of v.scenarios ?? []) {
    keys.add(scenarioCompareOptionValue(s));
    if (s.scenarioId != null) keys.add('s' + s.scenarioId);
  }
  return keys;
}

/** Keeps compare selectors aligned with persisted scenario UUIDs (prototype: sN by stable id). */
export function normalizeScenarioCompareSelection(
  compare: { caseId: string; version: number; from: string; to: string },
  v: Version,
  hasBase: boolean,
): { caseId: string; version: number; from: string; to: string } {
  const valid = validScenarioCompareKeys(v, hasBase);
  let { from, to } = compare;
  if (!valid.has(from)) from = hasBase ? 'base' : 'current';
  if (!valid.has(to)) to = 'current';
  return { ...compare, from, to };
}