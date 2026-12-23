import type { AppDatabase, WorkCopy } from '../domain/types';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';

export type WorkspaceFinancialDeps = {
  postFinancialCalculate: (caseId: string, body: Record<string, unknown>) => Promise<Record<string, unknown>>;
};

export type WorkspaceFinancialPreviewOpts = {
  /** Working-draft hours_per_month — aligns UI calcRow with POST /financial/calculate. */
  hoursPerMonth?: number | string | null;
  live?: boolean;
};

/** Staged financial preview for workspace totals only — must not update saved snapshot fields. */
export async function refreshWorkspaceFinancialPreview(
  deps: WorkspaceFinancialDeps,
  caseId: string,
  work: WorkCopy,
  db?: AppDatabase,
  opts?: WorkspaceFinancialPreviewOpts,
): Promise<Record<string, unknown> | null> {
  const hpm = opts?.hoursPerMonth;
  const body = buildFinancialCalculateBody(
    work,
    db,
    hpm != null && Number.isFinite(Number(hpm)) ? hpm : undefined,
    { live: opts?.live ?? true },
  );
  try {
    return await deps.postFinancialCalculate(caseId, body);
  } catch {
    return null;
  }
}