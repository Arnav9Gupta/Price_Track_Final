/** Request identity and dedupe for live scenario compare (offline-tested). */

export function compareRequestKey(caseId: string, fromKey: string, toKey: string): string {
  return `${caseId}|${fromKey}|${toKey}`;
}

export function compareSelectorKey(fromKey: string, toKey: string): string {
  return `${fromKey}|${toKey}`;
}

export function financialPreviewFingerprint(fin: Record<string, unknown> | null | undefined): string {
  if (!fin) return '';
  return [
    fin.provisional_total_cost,
    fin.provisional_total_revenue,
    fin.provisional_overall_cm_pct,
    (fin.blockers as unknown[])?.length ?? 0,
  ].join(':');
}

export function shouldSkipCompareFetch(opts: {
  requestKey: string;
  selectorKey: string;
  cachedSelectorKey: string | null | undefined;
  inFlightKey: string | null;
  failedAt: number | undefined;
  now: number;
  failCooldownMs: number;
}): boolean {
  if (opts.inFlightKey === opts.requestKey) return true;
  if (opts.failedAt != null && opts.now - opts.failedAt < opts.failCooldownMs) return true;
  if (opts.cachedSelectorKey === opts.selectorKey && opts.cachedSelectorKey) return true;
  return false;
}