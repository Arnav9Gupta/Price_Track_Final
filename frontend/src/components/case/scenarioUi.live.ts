import { money, pc } from '../../domain/format';
import { liveMoney, livePctFromFraction } from '../../live/liveFormatNumbers';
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
    'Compare uses GET /scenarios/compare (scenario engine). Current Draft row totals use GET /draft/financial-summary only — contracts may differ; totals are not auto-synchronized.'
  );
}

function peopleFromSide(side: Record<string, unknown> | undefined): number | null {
  const resources = side?.resources;
  if (!Array.isArray(resources)) return null;
  let sum = 0;
  let any = false;
  for (const row of resources) {
    const p = Number((row as { people?: unknown }).people);
    if (Number.isFinite(p)) {
      sum += p;
      any = true;
    }
  }
  return any ? sum : null;
}

export function liveScenarioComparisonRows(
  compare: ApiScenarioComparison | null | undefined,
  user: DemoUser,
  db: AppDatabase,
  mode: AppDataMode,
) {
  const financials = compare?.financial_differences;
  const previewBlocked = Boolean(compare?.comparison_blockers?.length);
  const peopleDiff = compare?.resources?.length
    ? compare.resources.filter((r) => r.change === 'matched' && r.differences && Object.values(r.differences as Record<string, unknown>).some((d) => d != null && Number(d) !== 0)).length
    : 0;
  const onshoreDiff = compare?.resources?.filter((r) => {
    const loc = (r.left as { location_type?: string } | undefined)?.location_type ?? (r.right as { location_type?: string } | undefined)?.location_type;
    return loc === 'Onshore' && r.change !== 'matched';
  }).length ?? 0;
  const offshoreDiff = compare?.resources?.filter((r) => {
    const loc = (r.left as { location_type?: string } | undefined)?.location_type ?? (r.right as { location_type?: string } | undefined)?.location_type;
    return loc === 'Offshore' && r.change !== 'matched';
  }).length ?? 0;

  if (!financials) {
    const rows = METRICS.map(({ label }) => ({
      label,
      left: 'Unavailable',
      right: 'Unavailable',
      diff: compare?.comparison_blockers?.length ? compare.comparison_blockers[0] : '—',
    }));
    const leftPeople = peopleFromSide(compare?.left);
    const rightPeople = peopleFromSide(compare?.right);
    rows.push({
      label: 'People',
      left: leftPeople != null ? String(leftPeople) : 'Unavailable',
      right: rightPeople != null ? String(rightPeople) : 'Unavailable',
      diff: leftPeople != null && rightPeople != null ? (rightPeople === leftPeople ? 'No change' : String(rightPeople - leftPeople)) : '—',
    });
    rows.push({
      label: 'Onshore / Offshore row changes',
      left: '—',
      right: '—',
      diff: `${onshoreDiff} onshore · ${offshoreDiff} offshore`,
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
            (kind === 'cm' ? `${Math.round(Math.abs(d * 100))} pp` : (mode === 'live' ? liveMoney(Math.abs(d)) : money(Math.abs(d))));
    } else if (previewBlocked && leftVal == null && rightVal == null) {
      diff = compare.comparison_blockers?.[0] ?? 'Blocked by financial governance';
    }
    return {
      label,
      left: fmtNum(leftVal, kind, user, db, mode, previewBlocked),
      right: fmtNum(rightVal, kind, user, db, mode, previewBlocked),
      diff,
    };
  });
  const leftPeople = peopleFromSide(compare.left);
  const rightPeople = peopleFromSide(compare.right);
  rows.push({
    label: 'People',
    left: leftPeople != null ? String(leftPeople) : 'Unavailable',
    right: rightPeople != null ? String(rightPeople) : 'Unavailable',
    diff:
      leftPeople != null && rightPeople != null
        ? rightPeople === leftPeople
          ? 'No change'
          : String(rightPeople - leftPeople)
        : '—',
  });
  rows.push({
    label: 'Onshore / Offshore row changes',
    left: '—',
    right: '—',
    diff: `${onshoreDiff} onshore · ${offshoreDiff} offshore`,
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