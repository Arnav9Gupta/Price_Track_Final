import type { AppDatabase, WorkCopy } from '../domain/types';
import { isPersistedResourceId, rowToCreatePayload, validateResourceRow } from './liveResourcePayload';
import { benchUiPercentToApiFraction } from './liveBenchAssumptions';

export function buildFinancialCalculateBody(
  work: WorkCopy,
  db?: AppDatabase,
  hoursPerMonth?: number | string,
  opts?: { live?: boolean },
) {
  const liveAuthoritative = opts?.live === true;
  const resources: Record<string, unknown>[] = [];
  for (const side of ['Onshore', 'Offshore'] as const) {
    const rows = side === 'Onshore' ? work.on : work.off;
    for (const row of rows) {
      const err = validateResourceRow(row, side);
      if (err) continue;
      const payload = rowToCreatePayload(row, side, db, { live: liveAuthoritative });
      if (isPersistedResourceId(row.id)) payload.draft_resource_id = row.id;
      resources.push(payload);
    }
  }
  const body: Record<string, unknown> = { resources };
  if (hoursPerMonth != null && Number.isFinite(Number(hoursPerMonth))) {
    body.hours_per_month = String(hoursPerMonth);
  }
  const benchFraction = benchUiPercentToApiFraction(work.bench);
  if (benchFraction != null) body.bench_loading_pct = benchFraction;
  return body;
}