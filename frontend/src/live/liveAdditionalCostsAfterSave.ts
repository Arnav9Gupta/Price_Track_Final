import type { AppDatabase, WorkCopy } from '../domain/types';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';

export type WorkspaceFinancialDeps = {
  postFinancialCalculate: (caseId: string, body: Record<string, unknown>) => Promise<Record<string, unknown>>;
};

/** Staged financial preview for workspace totals only — must not update saved snapshot fields. */
export async function refreshWorkspaceFinancialPreview(
  deps: WorkspaceFinancialDeps,
  caseId: string,
  work: WorkCopy,
  db?: AppDatabase,
): Promise<Record<string, unknown> | null> {
  const body = buildFinancialCalculateBody(work, db);
  try {
    return await deps.postFinancialCalculate(caseId, body);
  } catch {
    return null;
  }
}