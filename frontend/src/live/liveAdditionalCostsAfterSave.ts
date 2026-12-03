import type { WorkCopy } from '../domain/types';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';

export type WorkspaceFinancialDeps = {
  postFinancialCalculate: (caseId: string, body: Record<string, unknown>) => Promise<Record<string, unknown>>;
};

/** Staged financial preview for workspace totals only — must not update saved snapshot fields. */
export async function refreshWorkspaceFinancialPreview(
  deps: WorkspaceFinancialDeps,
  caseId: string,
  work: WorkCopy,
): Promise<Record<string, unknown> | null> {
  const body = buildFinancialCalculateBody(work);
  try {
    return await deps.postFinancialCalculate(caseId, body);
  } catch {
    return null;
  }
}