/** Default engine label when mandatory FIN-03 policy is enabled on the API (FIN03_MANDATORY_BENCH_POLICY). */
export const APPROVED_BENCH_PCT_LABEL = '5% (Step 6E)';

const BENCH_BLOCKER =
  'Snapshot bench assumption differs from the approved Step 6E 5% calculation (FIN-03)';

export function isProvisionalPreviewBlocked(blockers: string[] | null | undefined): boolean {
  return Boolean(blockers?.length);
}

export function describeSnapshotFinancialUnavailable(blockers: string[] | null | undefined): string {
  const b = (blockers ?? []).filter(Boolean);
  if (!b.length) return '';
  if (b.includes(BENCH_BLOCKER)) {
    return `Saved bench-loading assumptions differ from the approved ${APPROVED_BENCH_PCT_LABEL} policy. Provisional totals stay unavailable until assumptions align.`;
  }
  if (b.some((line) => line.includes('Legacy/incomplete'))) {
    return 'Snapshot inputs are incomplete under the current scenario contract and cannot be recalculated here.';
  }
  return '';
}

export { BENCH_BLOCKER };