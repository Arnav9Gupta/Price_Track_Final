/** Default engine label when mandatory FIN-03 policy is enabled on the API (FIN03_MANDATORY_BENCH_POLICY). */
export const APPROVED_BENCH_PCT_LABEL = '5% (Step 6E)';

const BENCH_BLOCKER =
  'Snapshot bench assumption differs from the approved Step 6E 5% calculation (FIN-03)';

export function isProvisionalPreviewBlocked(blockers: string[] | null | undefined): boolean {
  return Boolean(blockers?.length);
}

export function describeSnapshotFinancialUnavailable(blockers: string[] | null | undefined): string {
  const b = (blockers ?? []).filter(Boolean);
  if (!b.length) {
    return 'Provisional totals are recalculated from saved snapshot inputs when the Step 6E contract allows.';
  }
  if (b.includes(BENCH_BLOCKER)) {
    return (
      `Saved scenarios captured Working Draft bench_loading_pct (e.g. 10.00% in SQL). ` +
      `Provisional totals require ${APPROVED_BENCH_PCT_LABEL}; the engine does not silently recalculate with a different bench. ` +
      `pt.scenario_result total_cost / total_revenue / cm_pct remain NULL by design until an approved stored-result contract exists.`
    );
  }
  return b.join(' · ');
}

export { BENCH_BLOCKER };