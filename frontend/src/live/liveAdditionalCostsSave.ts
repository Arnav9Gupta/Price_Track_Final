import type { OdcRow } from '../domain/types';
import type { ApiAdditionalCost } from './apiTypes';
import { attachPt5bCostTypeIds } from './liveAdditionalCostCatalog';
import type { AdditionalCostsPutBody } from './liveAdditionalCostPayload';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';
import type { AdditionalCostsSaveResponse } from '../services/liveApiAdapter';

export type AdditionalCostsSaveDeps = {
  putAdditionalCosts: (caseId: string, body: AdditionalCostsPutBody) => Promise<AdditionalCostsSaveResponse>;
  fetchAdditionalCosts: (caseId: string) => Promise<unknown>;
};

/** PUT committed Additional Costs only — no resources, draft save, reopen, or staged financial calculate. */
export async function saveAdditionalCostsOnly(
  deps: AdditionalCostsSaveDeps,
  caseId: string,
  expectedRevision: string,
  staged: OdcRow[],
  catalog: ApiAdditionalCost[] = [],
): Promise<{ result: AdditionalCostsSaveResponse; costsRaw: unknown }> {
  const normalized = attachPt5bCostTypeIds(staged, catalog);
  const { costs, error } = validateAndBuildAdditionalCosts(normalized);
  if (error) throw new Error(error);
  const result = await deps.putAdditionalCosts(caseId, { expected_revision: expectedRevision, costs });
  const costsRaw = await deps.fetchAdditionalCosts(caseId);
  return { result, costsRaw };
}