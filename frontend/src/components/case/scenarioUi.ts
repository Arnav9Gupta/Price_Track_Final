import { totals } from '../../domain/calc';
import { money, pc } from '../../domain/format';
import { odcResult } from '../../domain/odc';
import { costOk, revOk } from '../../domain/permissions';
import { ensureScenarioBase, makeScenario } from '../../domain/scenario';
import type { AppDatabase, DemoUser, PricingCase, Version, WorkCopy } from '../../domain/types';

const UUID_COMPARE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function named(c: PricingCase, v: Version, work: WorkCopy, key: string) {
  if (key === 'base') return { name: 'Base Scenario', snapshot: ensureScenarioBase(c, v) };
  if (key === 'current') return { name: 'Current Draft', snapshot: makeScenario(c, v, work) };
  if (UUID_COMPARE.test(key.trim())) {
    const s = v.scenarios?.find((x) => x.apiScenarioId?.toLowerCase() === key.trim().toLowerCase());
    return s
      ? { name: s.scenarioName ?? 'Scenario ' + (s.scenarioId ?? ''), snapshot: s }
      : { name: 'Current Draft', snapshot: makeScenario(c, v, work) };
  }
  const id = Number(key.replace(/^s/, ''));
  const s = v.scenarios?.find((x) => x.scenarioId === id) ?? v.scenarios?.[id - 1];
  return s
    ? { name: s.scenarioName ?? 'Scenario ' + (s.scenarioId ?? ''), snapshot: s }
    : { name: 'Current Draft', snapshot: makeScenario(c, v, work) };
}

export function scenarioComparable(c: PricingCase, v: Version, snap: ReturnType<typeof makeScenario>, work: WorkCopy) {
  const x = snap.inputs;
  const t = snap.result;
  const rows = x.on.concat(x.off);
  const num = (r: unknown) => Number(r) || 0;
  return {
    cost: t.cost,
    rev: t.rev,
    cm: t.cm,
    people: rows.reduce((sum, r) => sum + num(r.ppl), 0),
    effort: rows.reduce((sum, r) => sum + num(r.ppl) * num(r.mo), 0),
    odc:
      x.legacyODC && x.legacyAdditionalCost
        ? Number(x.legacyAdditionalCost)
        : odcResult(x.odc, !!x.legacyODC).cost,
  };
}

export function scenarioComparisonRows(
  c: PricingCase,
  v: Version,
  work: WorkCopy,
  compare: { from: string; to: string },
  user: DemoUser,
  db: AppDatabase,
) {
  const from = named(c, v, work, compare.from);
  const to = named(c, v, work, compare.to);
  const a = scenarioComparable(c, v, from.snapshot, work);
  const b = scenarioComparable(c, v, to.snapshot, work);
  const visible = costOk(user, db);
  const fields: { label: string; key: keyof typeof a; kind: 'money' | 'cm' | 'count' }[] = [
    { label: 'Total Cost', key: 'cost', kind: 'money' },
    { label: 'Revenue', key: 'rev', kind: 'money' },
    { label: 'CM %', key: 'cm', kind: 'cm' },
    { label: 'People', key: 'people', kind: 'count' },
    { label: 'Additional Costs', key: 'odc', kind: 'money' },
  ];
  return fields.map(({ label, key, kind }) => {
    const leftVal = a[key];
    const rightVal = b[key];
    const fmt = (val: number | null) =>
      kind === 'cm' ? (val == null ? '—' : pc(val)) : kind === 'count' ? String(val) : money(val);
    let diff = '—';
    if (leftVal != null && rightVal != null) {
      if (kind === 'cm' || kind === 'money') {
        if (!visible && kind !== 'money') diff = 'Restricted';
        else if (kind === 'money' && !revOk(user) && key === 'rev') diff = 'Restricted';
        else {
          const d = (rightVal as number) - (leftVal as number);
          diff = d === 0 ? 'No change' : (d > 0 ? '↑ ' : '↓ ') + (kind === 'cm' ? Math.abs(d * 100).toFixed(1) + ' pp' : money(Math.abs(d)));
        }
      } else diff = rightVal === leftVal ? 'No change' : String(rightVal);
    }
    return { label, left: fmt(leftVal), right: fmt(rightVal), diff };
  });
}