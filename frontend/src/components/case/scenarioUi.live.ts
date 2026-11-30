import { money, pc } from '../../domain/format';
import { costOk, revOk } from '../../domain/permissions';
import type { AppDataMode } from '../../context/AppDataContext';
import type { ApiScenarioComparison } from '../../live/apiTypes';
import type { AppDatabase, DemoUser } from '../../domain/types';

const METRICS: Array<{ key: keyof NonNullable<ApiScenarioComparison['financial_differences']>; label: string; kind: 'money' | 'cm' }> = [
  { key: 'provisional_total_cost', label: 'Total Cost', kind: 'money' },
  { key: 'provisional_total_revenue', label: 'Revenue', kind: 'money' },
  { key: 'provisional_overall_cm_pct', label: 'CM %', kind: 'cm' },
  { key: 'saved_additional_cost', label: 'Additional Costs in total (saved)', kind: 'money' },
];

function fmtNum(val: unknown, kind: 'money' | 'cm', user: DemoUser, db: AppDatabase, mode: AppDataMode) {
  if (val == null) return '—';
  const n = Number(val);
  if (!Number.isFinite(n)) return '—';
  const visible = costOk(user, db, mode);
  if (kind === 'cm') return visible ? pc(n) : 'Restricted';
  if (kind === 'money' && !revOk(user)) return 'Restricted';
  return money(n);
}

/** Explains provisional_total vs financial-summary when Compare uses scenario engine. */
export function liveCompareSourceNote(
  compareUi: { from: string; to: string },
  hasCompare: boolean,
): string {
  if (!hasCompare) return '';
  const usesCurrent = compareUi.from === 'current' || compareUi.to === 'current';
  if (!usesCurrent) {
    return 'Comparison metrics use the scenario engine on saved snapshot inputs (GET /scenarios/compare).';
  }
  return (
    'Compare “Current Draft” uses the scenario compare path (scenario engine + committed Additional Costs at request time). ' +
    'The scenario table may show GET /draft/financial-summary until compare finishes — provisional totals can differ when draft assumptions (e.g. bench %) differ from the fixed 5% Step 6E bench in financial-summary, or when the draft changed between loads.'
  );
}

export function liveScenarioComparisonRows(
  compare: ApiScenarioComparison | null | undefined,
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
) {
  if (!compare?.financial_differences) {
    return METRICS.map(({ label }) => ({
      label,
      left: '—',
      right: '—',
      diff: compare?.comparison_blockers?.length ? compare.comparison_blockers[0] : '—',
    }));
  }
  const peopleDiff = compare.resources?.length
    ? compare.resources.filter((r) => r.change === 'matched' && r.differences && Object.values(r.differences as Record<string, unknown>).some((d) => d != null && Number(d) !== 0)).length
    : 0;
  const rows = METRICS.map(({ key, label, kind }) => {
    const slot = compare.financial_differences![key];
    const leftVal = slot?.left;
    const rightVal = slot?.right;
    const diffVal = slot?.difference;
    let diff = '—';
    if (diffVal != null && Number.isFinite(Number(diffVal))) {
      const d = Number(diffVal);
      diff = d === 0 ? 'No change' : (d > 0 ? '↑ ' : '↓ ') + (kind === 'cm' ? Math.abs(d * 100).toFixed(1) + ' pp' : money(Math.abs(d)));
    }
    return {
      label,
      left: fmtNum(leftVal, kind, user, db, mode),
      right: fmtNum(rightVal, kind, user, db, mode),
      diff,
    };
  });
  rows.push({
    label: 'Resource rows with numeric deltas',
    left: '—',
    right: '—',
    diff: String(peopleDiff),
  });
  if (compare.comparison_blockers?.length) {
    rows.push({
      label: 'Comparison blockers',
      left: compare.comparison_blockers.join(' · '),
      right: '—',
      diff: '—',
    });
  }
  return rows;
}