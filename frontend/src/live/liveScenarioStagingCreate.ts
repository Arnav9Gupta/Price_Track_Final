import type { AppDatabase, WorkCopy } from '../domain/types';
import { validateResourceRates } from './liveResourceRates';
import type { ApiAdditionalCost } from './apiTypes';
import { attachPt5bCostTypeIds } from './liveAdditionalCostCatalog';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';
import {
  isPersistedResourceId,
  rowToCreatePayload,
  validateResourceRow,
} from './liveResourcePayload';

export type StagingScenarioCreateBody = {
  scenario_name: string;
  expected_draft_revision: string;
  resources: Record<string, unknown>[];
  additional_costs: {
    cost_type_id: string;
    quantity: string;
    unit_cost: string;
    months: string;
  }[];
  financial_assumptions?: {
    bench_loading_pct?: string;
    hours_per_month?: string;
    discount_pct?: string;
    currency_code?: string;
  };
};

function benchFraction(bench: WorkCopy['bench']): string | undefined {
  const raw = typeof bench === 'string' ? bench.trim() : bench;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0) return undefined;
  const fraction = n > 1 ? n / 100 : n;
  if (fraction > 1) return undefined;
  return String(fraction);
}

/** Full snapshot capture for POST /scenarios (staging workspace, not override-only). */
export function buildStagingScenarioCreateBody(
  scenarioName: string,
  expectedDraftRevision: string,
  committed: WorkCopy,
  staging: WorkCopy,
  catalog: ApiAdditionalCost[] = [],
  db?: AppDatabase,
): { body: StagingScenarioCreateBody; error: string | null } {
  if (!/^[0-9a-f]{64}$/i.test(expectedDraftRevision)) {
    return { body: null as unknown as StagingScenarioCreateBody, error: 'Working draft revision is unavailable — refresh and try again.' };
  }
  const resources: Record<string, unknown>[] = [];
  const sides: Array<['Onshore' | 'Offshore', typeof staging.on]> = [
    ['Onshore', staging.on],
    ['Offshore', staging.off],
  ];
  for (const [side, rows] of sides) {
    for (const row of rows) {
      const err = validateResourceRow(row, side);
      if (err) return { body: null as unknown as StagingScenarioCreateBody, error: err };
      if (db) {
        const rateErr = validateResourceRates(row, side, db);
        if (rateErr) return { body: null as unknown as StagingScenarioCreateBody, error: rateErr };
      }
      const payload = rowToCreatePayload(row, side, db);
      payload.scenario_resource_id = crypto.randomUUID();
      if (isPersistedResourceId(row.id)) {
        payload.source_draft_resource_id = row.id.toLowerCase();
      } else {
        payload.source_draft_resource_id = null;
      }
      resources.push(payload);
    }
  }
  if (!resources.length) {
    return { body: null as unknown as StagingScenarioCreateBody, error: 'Add at least one complete resource before saving a scenario.' };
  }
  const normalized = attachPt5bCostTypeIds(staging.odc, catalog);
  const { costs, error: costsError } = validateAndBuildAdditionalCosts(normalized);
  if (costsError) return { body: null as unknown as StagingScenarioCreateBody, error: costsError };

  const body: StagingScenarioCreateBody = {
    scenario_name: scenarioName,
    expected_draft_revision: expectedDraftRevision.toLowerCase(),
    resources,
    additional_costs: costs,
  };

  const stagedBench = benchFraction(staging.bench);
  const committedBench = benchFraction(committed.bench);
  if (stagedBench != null && stagedBench !== committedBench) {
    body.financial_assumptions = { bench_loading_pct: stagedBench };
  }

  return { body, error: null };
}