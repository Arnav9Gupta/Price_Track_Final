import type { Version } from '../domain/types';
import type { ApiPricingVersion } from './apiTypes';
import { odcDefaults } from '../domain/odc';

const UNAVAIL = '—';

/** Working-draft UI version number: one above highest captured pricing version (or 1 when none). */
export function resolveWorkingDraftVersionNumber(versions: ApiPricingVersion[]): number {
  const header = versions[0];
  if (header?.version_number != null) {
    return Number(header.version_number) + 1;
  }
  const nums = versions.map((v) => v.version_number).filter((n): n is number => n != null && Number.isFinite(n));
  return nums.length ? Math.max(...nums) + 1 : 1;
}

/** Read-only pricing-version headers for Review / version selector (no resource rows). */
export function historicalPricingVersionStubs(versions: ApiPricingVersion[], workingN: number): Version[] {
  const seen = new Set<number>();
  const stubs: Version[] = [];
  for (const row of versions) {
    const n = row.version_number != null ? Number(row.version_number) : NaN;
    if (!Number.isFinite(n) || n >= workingN || seen.has(n)) continue;
    seen.add(n);
    stubs.push({
      n,
      state: row.version_status?.trim() || 'Captured',
      on: [],
      off: [],
      bench: 0,
      by: UNAVAIL,
      ts: row.approved_at ?? new Date(0).toISOString(),
      savedSig: `historical-${n}`,
      savedRes: null,
      odc: odcDefaults(),
      lifecycle: undefined,
    });
  }
  return stubs.sort((a, b) => a.n - b.n);
}