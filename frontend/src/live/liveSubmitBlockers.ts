import type { LiveCaseBundle } from '../context/AppDataContext';
import type { PricingCase, Version } from '../domain/types';
import type { CaseCheck } from '../domain/caseChecks';
import type { VersionApprovalDetail } from './liveApprovalByVersion';

export function versionApprovalDetail(
  bundle: LiveCaseBundle | null | undefined,
  versionNumber: number,
): VersionApprovalDetail | null {
  const map = bundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null> | undefined;
  if (!map) return null;
  return map[versionNumber] ?? null;
}

export function versionPendingApproval(
  bundle: LiveCaseBundle | null | undefined,
  versionNumber: number,
): boolean {
  const detail = versionApprovalDetail(bundle, versionNumber);
  return String(detail?.request?.status ?? '') === 'Pending';
}

export function liveBackendSubmitBlockers(bundle: LiveCaseBundle | null | undefined): CaseCheck[] {
  const readiness = bundle?.approvalReadiness as { blockers?: string[] } | null | undefined;
  const msgs = readiness?.blockers ?? [];
  return msgs.map((message): CaseCheck => [false, message]);
}

export function mergeLiveSubmitBlockers(
  caseChecks: CaseCheck[],
  bundle: LiveCaseBundle | null | undefined,
  c: PricingCase,
  v: Version,
): CaseCheck[] {
  const fails = caseChecks.filter((row) => !row[0]);
  const backend = liveBackendSubmitBlockers(bundle);
  const pending = versionPendingApproval(bundle, v.n);
  const extra: CaseCheck[] = pending
    ? [[false, `V${v.n} is pending approval review — use Review & History`]]
    : [];
  if (String(c.status ?? '').includes('Awaiting') && pending) {
    extra.push([false, 'Submit is unavailable while an approval request is pending']);
  }
  const seen = new Set<string>();
  const merged: CaseCheck[] = [];
  for (const row of [...fails, ...backend, ...extra]) {
    if (seen.has(row[1])) continue;
    seen.add(row[1]);
    merged.push(row);
  }
  return merged;
}