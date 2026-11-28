import { COLS } from './constants';
import { calcRow, totals } from './calc';
import { money } from './format';
import { costOk, revOk } from './permissions';
import { isRenewal } from './deckHelpers';
import type { AppDatabase, DemoUser, PricingCase, Version } from './types';

function q(x: unknown) {
  return '"' + String(x == null ? '' : x).replace(/"/g, '""') + '"';
}

export function buildCaseCsv(c: PricingCase, v: Version, user: DemoUser, db: AppDatabase) {
  const t = totals(v.on, v.off, v.bench, v.odc, !!v.legacyODC, Number(v.legacyAdditionalCost) || 0);
  const rows: string[][] = [
    ['Case', c.id],
    ['Proposal', c.prop],
    ['Version', `V${v.n} ${v.state}`],
    ['Note', 'Synthetic demo — not Finance-approved'],
    ['Region', c.region || ''],
  ];
  if (isRenewal(c)) rows.push(['Regional COLA (%)', String(v.colaSnapshot?.pct ?? 'Not configured')]);
  rows.push([
    isRenewal(c) ? 'Calculated revenue including regional COLA' : 'Calculated revenue',
    revOk(user) ? (t.rev == null ? 'Unavailable' : String(t.rev)) : 'Restricted',
  ]);
  if (costOk(user, db)) {
    rows.push(['Total cost', t.cost == null ? 'Unavailable' : String(t.cost)]);
    rows.push(['Contribution margin (%)', t.cm == null ? 'Unavailable' : String(t.cm * 100)]);
  }
  rows.push([]);
  for (const side of ['Onshore', 'Offshore'] as const) {
    const cols = COLS[side].filter((x) => costOk(user, db) || !x[2]);
    rows.push([side]);
    rows.push(cols.map((x) => x[1]));
    const data = side === 'Onshore' ? v.on : v.off;
    for (const r of data) {
      rows.push(
        cols.map((x) => {
          const key = x[0];
          if (key === 'unused') return r.bill === '' || r.bill == null ? '' : String(100 - Number(r.bill));
          if (key === 'covered') return Number(r.bill) === 100 ? 'Not Applicable' : r.covered || 'Unconfirmed';
          if (['cat', 'role', 'exp', 'ppl', 'mo', 'bill', 'notes'].includes(key)) return String((r as Record<string, unknown>)[key] ?? '');
          const xcalc = calcRow(side, r);
          if (key === 'tc') return xcalc.cost == null ? '' : String(xcalc.cost);
          if (key === 'tr') return xcalc.rev == null ? '' : String(xcalc.rev);
          const m = xcalc.m;
          const vkey = key as 'c1' | 'ctc' | 'rph';
          return m?.v?.[vkey] != null ? String(m.v[vkey]) : '';
        }),
      );
    }
    rows.push([]);
  }
  rows.push(['Preview disclaimer', 'CSV export preview — not Finance-approved']);
  return rows.map((line) => line.map(q).join(',')).join('\r\n');
}

export function buildAuditCsv(db: AppDatabase) {
  const lines = db.cases
    .flatMap((c) => c.ev.map((e) => ({ ...e, caseId: c.id })))
    .sort((a, b) => b.ts.localeCompare(a.ts))
    .slice(0, 200)
    .map((e) => [e.ts, e.caseId, e.who, e.type, e.v || '', e.txt].map(q).join(','));
  return ['Time,Case,Actor,Event,Version,Detail', ...lines].join('\r\n');
}

export function csvDownloadHint(filename: string, body: string) {
  return { filename, body, lines: body.split('\n').length, revenueNote: body.includes('Restricted') ? 'Some fields restricted for identity' : undefined };
}