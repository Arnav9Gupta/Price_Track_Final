import { AWAIT } from '../../domain/constants';
import { calcRow, totals } from '../../domain/calc';
import { money } from '../../domain/format';
import { displayMoney } from '../../live/liveDisplay';
import type { AppDataMode } from '../../context/AppDataContext';
import { activeStep, costOk, latest, myStep, revOk, stCls } from '../../domain/permissions';
import { isRenewal } from '../../domain/deckHelpers';
import type { DemoUser, PricingCase, UiState } from '../../domain/types';

export function hrPending(c: PricingCase, user: DemoUser) {
  if (c.hrRequests?.length) return c.hrRequests.some((q) => !q.responses[user.name]);
  return !!(c.hr?.assigned.includes(user.name) && !c.hr?.resp[user.name]);
}

export function kpiDefs(user: DemoUser) {
  const aw = (c: PricingCase) => AWAIT.includes(c.status);
  const rw = (c: PricingCase) => ['Rework Required', 'Revision Requested'].includes(c.status);
  if (user.cls === 'est')
    return [
      ['Assigned requests', (c: PricingCase) => c.status === 'Requested'],
      ['In progress', (c: PricingCase) => c.status === 'In Progress'],
      ['Awaiting approval', aw],
      ['Rework / revision', rw],
      ['Approved', (c: PricingCase) => c.status === 'Approved'],
    ] as const;
  if (user.cls === 'cp')
    return [
      ['Owned cases', () => true],
      ['Requested / in progress', (c: PricingCase) => ['Requested', 'In Progress'].includes(c.status)],
      ['Awaiting approval', aw],
      ['Revision context', rw],
      ['Approved pricing', (c: PricingCase) => c.status === 'Approved'],
    ] as const;
  if (user.cls === 'rev')
    return [
      ['Needs my review', (c: PricingCase) => !!myStep(c, user)],
      ['Waiting on others', (c: PricingCase) => aw(c) && !myStep(c, user)],
      ['Approved', (c: PricingCase) => c.status === 'Approved'],
      ['Returned / revision', rw],
      ['All my cases', () => true],
    ] as const;
  if (user.cls === 'hr') {
    const name = user.name;
    return [
      ['My missing-cost tasks', (c: PricingCase) => hrPending(c, user)],
      [
        'Responded',
        (c: PricingCase) =>
          c.hrRequests?.length ? c.hrRequests.some((q) => !!q.responses[name]) : !!c.hr?.resp[name],
      ],
      ['All assigned', () => true],
    ] as const;
  }
  return [
    ['All cases', () => true],
    ['Awaiting approval', aw],
    ['Exception route', (c: PricingCase) => c.route?.pol === 'exception'],
    ['Approved', (c: PricingCase) => c.status === 'Approved'],
    ['Rework / revision', rw],
  ] as const;
}

export function filteredCases(
  cases: PricingCase[],
  f: {
    q: string;
    status: string;
    acc: string;
    bu: string;
    cap: string;
    model: string;
    asg: string;
    oppType: string;
    kpi: number;
  },
  user: DemoUser,
) {
  const K = kpiDefs(user);
  const k = f.kpi >= 0 ? K[f.kpi] : null;
  const q = f.q.toLowerCase();
  return cases.filter(
    (c) =>
      (!k || k[1](c)) &&
      (!q || [c.id, c.opp, c.prop, c.acc, c.oppId].join(' ').toLowerCase().includes(q)) &&
      (!f.status || c.status === f.status) &&
      (!f.acc || c.acc === f.acc) &&
      (!f.bu || c.bu === f.bu) &&
      (!f.cap || c.cap === f.cap) &&
      (!f.model || c.model === f.model) &&
      (!f.asg || c.est === f.asg) &&
      (!f.oppType || c.oppType === f.oppType),
  );
}

function eventTs(c: PricingCase, mode: UiState['sortBy']) {
  const ev = [...c.ev].sort((a, b) => a.ts.localeCompare(b.ts));
  const pick = mode === 'age' ? ev[0] : ev[ev.length - 1];
  return pick?.ts || '';
}

export function sortCases(cases: PricingCase[], sortBy: UiState['sortBy']) {
  const list = [...cases];
  list.sort((a, b) => {
    if (sortBy === 'name') return a.opp.localeCompare(b.opp);
    if (sortBy === 'account') return a.acc.localeCompare(b.acc);
    if (sortBy === 'est') return a.est.localeCompare(b.est);
    if (sortBy === 'status') return a.status.localeCompare(b.status);
    const da = eventTs(a, sortBy);
    const db = eventTs(b, sortBy);
    return sortBy === 'age' ? da.localeCompare(db) : db.localeCompare(da);
  });
  return list;
}

export function calcRevTxt(
  c: PricingCase,
  user: DemoUser,
  db: { costPerm: Record<string, boolean> },
  mode: AppDataMode = 'preview',
) {
  if (!revOk(user)) return 'Not available';
  const v = latest(c);
  if (v.savedRes?.rev != null && Number.isFinite(v.savedRes.rev)) {
    return displayMoney(v.savedRes.rev, mode);
  }
  const t = totals(v.on, v.off, v.bench, v.odc, !!v.legacyODC, Number(v.legacyAdditionalCost) || 0);
  return t.rev == null ? 'Unavailable — incomplete' : displayMoney(t.rev, mode);
}

export function quoteTxt(c: PricingCase, user: DemoUser, mode: AppDataMode = 'preview') {
  if (!revOk(user)) return 'Not available';
  return c.quote ? displayMoney(typeof c.quote === 'number' ? c.quote : 0, mode) : 'Not set';
}

export function nextAction(c: PricingCase) {
  const s = activeStep(c);
  return s
    ? `${s.role} review — ${s.who}`
    : (
        {
          Requested: 'Estimator to start draft',
          'In Progress': 'Estimator to complete and submit',
          Approved: 'None — approved (demo)',
          'Rework Required': 'Estimator to revise and resubmit',
          'Revision Requested': 'Estimator to complete revised draft',
        } as Record<string, string>
      )[c.status] || '—';
}

export function tasks(user: DemoUser, cases: PricingCase[]) {
  const o: [PricingCase, string, string][] = [];
  for (const c of cases) {
    if (user.cls === 'est' && c.est === user.name) {
      const v = latest(c);
      if (c.status === 'Requested') o.push([c, 'Start estimate for ' + c.id, 'sec-eff']);
      else if (c.status === 'Rework Required') o.push([c, c.id + ': address BU feedback and resubmit', 'sec-rev']);
      else if (c.status === 'Revision Requested') o.push([c, c.id + ': complete revised draft V' + v.n, 'sec-eff']);
      else if (c.status === 'In Progress') {
        const hit = [
          ...v.on.map((r, i) => ['Onshore', i, calcRow('Onshore', r)] as const),
          ...v.off.map((r, i) => ['Offshore', i, calcRow('Offshore', r)] as const),
        ].find((x) => x[2].cost == null || x[2].rev == null);
        if (hit) o.push([c, c.id + ': resolve missing rate (row ' + (hit[1] + 1) + ')', 'r-' + hit[0] + '-' + hit[1]]);
        else o.push([c, c.id + ': finish and submit for BU approval', 'sec-eff']);
      }
    }
    if (user.cls === 'rev' && myStep(c, user)) o.push([c, 'Review ' + c.id + ' — ' + c.opp, 'sec-rev']);
    if (user.cls === 'cp' && c.status === 'Approved') o.push([c, c.id + ': approved pricing available', 'sec-fin']);
    if (user.cls === 'cp' && ['Revision Requested', 'Rework Required'].includes(c.status))
      o.push([c, c.id + ': revision in progress', 'sec-rev']);
    if (user.cls === 'hr' && hrPending(c, user)) o.push([c, c.id + ': provide missing-cost response', 'sec-rev']);
    if (user.cls === 'hr') {
      for (const q of c.hrRequests ?? []) {
        if (!q.responses[user.name] && !o.some((t) => t[0].id === c.id)) {
          o.push([c, c.id + ': supply price for ' + q.role, 'sec-rev']);
        }
      }
    }
    if (user.cls === 'gov' && c.status === 'Escalated to CEO — outside this demo')
      o.push([c, c.id + ': external CEO approval pending (read-only)', 'sec-rev']);
    if (isRenewal(c)) {
      const v = latest(c);
      if (c.bur === user.name && v.renewal?.exception?.status === 'Pending') {
        o.push([c, c.id + ': BU Head no-COLA approval needed', 'sec-eff']);
      }
      if (c.cp === user.name && v.renewal?.review === 'Pending') {
        o.push([c, c.id + ': review applied COLA', 'sec-eff']);
      }
    }
  }
  return o;
}

export { stCls, costOk };