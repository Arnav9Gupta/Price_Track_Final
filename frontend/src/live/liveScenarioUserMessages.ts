/** Business-facing scenario financial messages (hide API/engine implementation detail). */

const LEGACY_INCOMPLETE =
  'Legacy/incomplete snapshot cannot be edited, applied or independently recalculated';

export function userFacingScenarioBlocker(message: string): string | null {
  const line = message.trim();
  if (!line) return null;
  if (line === LEGACY_INCOMPLETE || line.includes('legacy/incomplete snapshot')) {
    return 'This snapshot was captured before the current scenario contract. It cannot be recalculated or applied until repaired from authoritative history.';
  }
  if (line.includes('FIN-03') || line.toLowerCase().includes('bench assumption')) {
    return 'Saved bench-loading assumptions differ from the approved calculation policy. Provisional totals are unavailable until assumptions match the working draft policy.';
  }
  if (line.includes('Incomplete snapshot financial assumptions')) {
    return 'Snapshot financial assumptions are incomplete. Save the working draft after inputs are complete, then capture scenarios again.';
  }
  if (line.includes('Inconsistent committed Additional Costs')) {
    return 'Committed Additional Costs on the working draft are inconsistent. Save Additional Costs from the pricing workspace before using Simulation.';
  }
  if (line.startsWith('Recalculated with ') || line.includes('no achieved GM')) {
    return null;
  }
  if (line.includes('GET /') || line.includes('POST /')) {
    return null;
  }
  return line;
}

function isUuidMissingRateBlocker(line: string): boolean {
  return line.startsWith('Missing effective rates for resource ');
}

function isHumanMissingRateBlocker(line: string): boolean {
  return line.includes('Cost $/hr and Price $/hr are required');
}

export function userFacingScenarioBlockers(blockers: string[] | null | undefined): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  let hasHumanRateBlocker = false;
  for (const raw of blockers ?? []) {
    const mapped = userFacingScenarioBlocker(raw);
    if (!mapped) continue;
    if (isHumanMissingRateBlocker(mapped)) hasHumanRateBlocker = true;
  }
  for (const raw of blockers ?? []) {
    const mapped = userFacingScenarioBlocker(raw);
    if (!mapped || seen.has(mapped)) continue;
    if (hasHumanRateBlocker && isUuidMissingRateBlocker(mapped)) continue;
    seen.add(mapped);
    out.push(mapped);
  }
  return out;
}

export function userFacingScenarioWarnings(warnings: string[] | null | undefined): string[] {
  return (warnings ?? [])
    .map((w) => userFacingScenarioBlocker(w))
    .filter((w): w is string => Boolean(w));
}

export function scenarioSnapshotApplyReady(entry: {
  apiScenarioId?: string;
  revision?: string;
  stale?: boolean;
  financialBlockers?: string[] | null;
  result?: { cost: number | null; rev: number | null; cm: number | null };
}): boolean {
  if (!entry.apiScenarioId || !entry.revision || entry.stale) return false;
  const blockers = entry.financialBlockers ?? [];
  if (blockers.some((b) => b.includes(LEGACY_INCOMPLETE) || b.toLowerCase().includes('legacy/incomplete'))) {
    return false;
  }
  const facing = userFacingScenarioBlockers(blockers);
  if (facing.length) return false;
  const totals = entry.result;
  const hasTotals =
    totals != null &&
    [totals.cost, totals.rev, totals.cm].some((v) => v != null && Number.isFinite(v));
  return hasTotals;
}