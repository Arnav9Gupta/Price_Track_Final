import type { ApiVersionSnapshot } from './liveVersionSnapshot';

/** Parse authoritative captured hours; null when missing or invalid (do not default to 160). */
export function parseCapturedHoursPerMonth(raw: unknown): number | null {
  if (raw == null || raw === '') return null;
  const n = Number(raw);
  return Number.isFinite(n) && n > 0 ? n : null;
}

export function extractScenarioStoredHours(stored: Record<string, unknown> | null | undefined): number | null {
  if (!stored || typeof stored !== 'object') return null;
  return parseCapturedHoursPerMonth(stored.hours_per_month);
}

export function extractVersionSnapshotHours(snapshot: ApiVersionSnapshot): number | null {
  const fromAssumptions = parseCapturedHoursPerMonth(snapshot.assumptions?.hours_per_month);
  if (fromAssumptions != null) return fromAssumptions;
  const prov = snapshot.provisional_result?.preview_json;
  if (prov != null && typeof prov === 'object') {
    const fromPreview = parseCapturedHoursPerMonth((prov as { hours_per_month?: unknown }).hours_per_month);
    if (fromPreview != null) return fromPreview;
  }
  if (typeof prov === 'string') {
    try {
      const parsed = JSON.parse(prov) as { hours_per_month?: unknown };
      return parseCapturedHoursPerMonth(parsed.hours_per_month);
    } catch {
      return null;
    }
  }
  return parseCapturedHoursPerMonth((snapshot as { hours_per_month?: unknown }).hours_per_month);
}