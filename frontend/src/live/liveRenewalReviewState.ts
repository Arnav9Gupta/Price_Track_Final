/** Regional COLA table row model — mirrors RenewalWorkspace (Live). */
import { validRegionalPct } from '../domain/renewalCola';
import type { PricingCase, Version } from '../domain/types';

export type RenewalReviewApi = {
  region?: string | null;
  master_cola_pct?: number | string | null;
  master_owner?: string | null;
  master_effective_from?: string | null;
  version_cola_pct?: number | string | null;
  version_number?: number | null;
  mandatory_cola?: boolean;
  client_partner_review?: string | null;
  contract_end_date?: string | null;
  contract_end_date_only?: string | null;
  salesforce_close_date?: string | null;
  prior_sow_weekly_hours?: number | string | null;
  actual_weekly_hours?: number | string | null;
  utilization_unavailable_reason?: string | null;
  can_mark_reviewed?: boolean;
};

export function numOrNull(v: unknown): number | null {
  if (v == null || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function resolveVersionColaPct(c: PricingCase, v: Version, api?: RenewalReviewApi | null): number | null {
  const fromVersion = v.colaSnapshot?.pct;
  if (validRegionalPct(fromVersion)) return fromVersion;
  const fromApi = numOrNull(api?.version_cola_pct);
  return fromApi;
}

export function resolveMasterColaPct(
  masterPctFromDb: number | null | undefined,
  api?: RenewalReviewApi | null,
): number | null {
  if (validRegionalPct(masterPctFromDb)) return masterPctFromDb;
  const fromApi = numOrNull(api?.master_cola_pct);
  return fromApi;
}

export function colaCalculationLabel(
  mandatoryCola: boolean,
  snapshotPct: number | null,
): string {
  if (!mandatoryCola) return 'Historical calculation preserved.';
  if (!validRegionalPct(snapshotPct)) {
    return 'Revenue and margin unavailable until the regional percentage is configured.';
  }
  const mult = (1 + snapshotPct / 100).toFixed(4).replace(/0+$/, '').replace(/\.$/, '');
  return `Base revenue × ${mult} before version discount`;
}