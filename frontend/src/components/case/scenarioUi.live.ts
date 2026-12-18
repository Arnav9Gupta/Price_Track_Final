import { money, pc } from '../../domain/format';
import { liveMoney, livePctFromFraction } from '../../live/liveFormatNumbers';
import { costOk, revOk } from '../../domain/permissions';
import type { AppDataMode } from '../../context/AppDataContext';
import type { ApiScenarioComparison } from '../../live/apiTypes';
import type { AppDatabase, DemoUser } from '../../domain/types';
import { workloadDifference, workloadFromCompareSide } from '../../live/liveScenarioWorkload';

const METRICS: Array<{ key: keyof NonNullable<ApiScenarioComparison['financial_differences']>; label: string; kind: 'money' | 'cm' }> = [
  { key: 'provisional_total_cost', label: 'Total Cost', kind: 'money' },
  { key: 'provisional_total_revenue', label: 'Revenue', kind: 'money' },
  { key: 'provisional_overall_cm_pct', label: 'CM %', kind: 'cm' },
  { key: 'saved_additional_cost', label: 'Additional Costs', kind: 'money' },
];

function fmtNum(
  val: unknown,
  kind: 'money' | 'cm',
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
  blocked: boolean,
) {
  if (val == null) return blocked ? 'Unavailable' : '—';
  const n = Number(val);
  if (!Number.isFinite(n)) return '—';
  const visible = costOk(user, db, mode);
  const live = mode === 'live';
  if (kind === 'cm') return visible ? (live ? livePctFromFraction(n) : pc(n)) : 'Restricted';
  if (kind === 'money' && !revOk(user, db, mode)) return 'Restricted';
  return live ? liveMoney(n) : money(n);
}

/** Reserved for development diagnostics only — not shown in the business UI. */
export function liveCompareSourceNote(_compareUi: { from: string; to: string }, _hasCompare: boolean): string {
  return '';
}

function fmtCount(val: number | null, blocked: boolean): string {
  if (val == null) return blocked ? 'Unavailable' : '—';
  return String(val);
}

export function liveScenarioComparisonRows(
  compare: ApiScenarioComparison | null | undefined,
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
) {
  const financials = compare?.financial_differences;
  const previewBlocked = Boolean(compare?.comparison_blockers?.length);
  const leftWorkload = workloadFromCompareSide(compare?.left);
  const rightWorkload = workloadFromCompareSide(compare?.right);

  if (!financials) {
    const rows = METRICS.map(({ label }) => ({
      label,
      left: 'Unavailable',
      right: 'Unavailable',
      diff: previewBlocked ? 'Unavailable' : '—',
    }));
    rows.push({
      label: 'People – role requirements',
      left: fmtCount(leftWorkload.peopleRoleRequirements, previewBlocked),
      right: fmtCount(rightWorkload.peopleRoleRequirements, previewBlocked),
      diff: workloadDifference(leftWorkload, rightWorkload, 'peopleRoleRequirements'),
    });
    rows.push({
      label: 'Effort – person-months',
      left: fmtCount(leftWorkload.effortPersonMonths, previewBlocked),
      right: fmtCount(rightWorkload.effortPersonMonths, previewBlocked),
      diff: workloadDifference(leftWorkload, rightWorkload, 'effortPersonMonths'),
    });
    rows.push({
      label: 'Longest duration – months',
      left: fmtCount(leftWorkload.longestDurationMonths, previewBlocked),
      right: fmtCount(rightWorkload.longestDurationMonths, previewBlocked),
      diff: workloadDifference(leftWorkload, rightWorkload, 'longestDurationMonths'),
    });
    return rows;
  }

  const rows = METRICS.map(({ key, label, kind }) => {
    const slot = compare.financial_differences![key];
    const leftVal = slot?.left;
    const rightVal = slot?.right;
    const diffVal = slot?.difference;
    let diff = '—';
    if (diffVal != null && Number.isFinite(Number(diffVal))) {
      const d = Number(diffVal);
      diff =
        d === 0
          ? 'No change'
          : (d > 0 ? '↑ ' : '↓ ') +
            (kind === 'cm' ? `${Math.abs(d * 100).toFixed(1)} pp` : (mode === 'live' ? liveMoney(Math.abs(d)) : money(Math.abs(d))));
    } else if (previewBlocked && leftVal == null && rightVal == null) {
      diff = 'Unavailable';
    }
    return {
      label,
      left: fmtNum(leftVal, kind, user, db, mode, previewBlocked),
      right: fmtNum(rightVal, kind, user, db, mode, previewBlocked),
      diff,
    };
  });

  rows.push({
    label: 'People – role requirements',
    left: fmtCount(leftWorkload.peopleRoleRequirements, previewBlocked),
    right: fmtCount(rightWorkload.peopleRoleRequirements, previewBlocked),
    diff: workloadDifference(leftWorkload, rightWorkload, 'peopleRoleRequirements'),
  });
  rows.push({
    label: 'Effort – person-months',
    left: fmtCount(leftWorkload.effortPersonMonths, previewBlocked),
    right: fmtCount(rightWorkload.effortPersonMonths, previewBlocked),
    diff: workloadDifference(leftWorkload, rightWorkload, 'effortPersonMonths'),
  });
  rows.push({
    label: 'Longest duration – months',
    left: fmtCount(leftWorkload.longestDurationMonths, previewBlocked),
    right: fmtCount(rightWorkload.longestDurationMonths, previewBlocked),
    diff: workloadDifference(leftWorkload, rightWorkload, 'longestDurationMonths'),
  });

  return rows;
}