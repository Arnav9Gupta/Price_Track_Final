import { fT, money } from '../domain/format';
import { formatLiveCm, parseLiveFinancial } from './liveFinancial';
import { describeSnapshotFinancialUnavailable } from './liveScenarioFinancial';

export function formatLiveSavedCalculation(
  savedFinancial: Record<string, unknown> | null | undefined,
  draftSavedAt: string | null | undefined,
): string {
  if (!draftSavedAt) return 'No saved calculation yet.';
  const raw = savedFinancial ?? null;
  const blockerList = Array.isArray((raw as { blockers?: unknown })?.blockers)
    ? ((raw as { blockers: string[] }).blockers ?? [])
    : [];
  const fin = parseLiveFinancial(raw);
  if (!fin || fin.provisionalRevenue == null) {
    const detail = describeSnapshotFinancialUnavailable(blockerList.length ? blockerList : fin?.blockers);
    return `Saved draft revision on file · saved ${fT(draftSavedAt)} · ${detail}`;
  }
  const rev = money(Math.round(fin.provisionalRevenue));
  const cm =
    fin.provisionalCm == null
      ? ''
      : ` · CM ${Math.round(fin.provisionalCm * 100)}%`;
  return `Revenue ${rev}${cm} · saved ${fT(draftSavedAt)}`;
}

/** @internal for selfcheck — exposes blocker-free saved line only */
export function savedCalculationUsesBlockers(text: string): boolean {
  return /FIN-0|Backend blocked/i.test(text);
}