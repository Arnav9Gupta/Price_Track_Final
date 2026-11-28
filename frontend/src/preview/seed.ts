import { enrichDeckDatabase } from './seedEnrich';
import { totals, versionSig } from '../domain/calc';
import { USERS } from '../domain/constants';
import { fixedAdditionalNotes, odcDefaults } from '../domain/odc';
import { clone, newRowId, resetRowIdSeed, T } from '../domain/format';
import { ensureScenarioBase, scenarioIdentity } from '../domain/scenario';
import type { AppDatabase, PricingCase, ResourceRow } from '../domain/types';

function R(args: [string, string, string, number, number, number], notes?: string): ResourceRow {
  return {
    id: newRowId(),
    cat: args[0],
    role: args[1],
    exp: args[2],
    ppl: args[3],
    mo: args[4],
    bill: args[5],
    notes: notes || '',
  };
}

export function seedDatabase(): AppDatabase {
  resetRowIdSeed();
  const cases: PricingCase[] = [];

  type MkInput = Omit<Partial<PricingCase>, 'vs'> &
    Pick<PricingCase, 'id' | 'opp' | 'oppId' | 'prop'> & { vs?: Partial<import('../domain/types').Version>[] };

  const mk = (o: MkInput) => {
    const { vs: vsIn, ...rest } = o;
    const c: PricingCase = {
      status: 'In Progress',
      model: 'FTE',
      cur: 'USD',
      stage: 'Propose',
      vs: [],
      ev: [],
      route: null,
      fin: null,
      exec: null,
      quote: null,
      hr: null,
      type: 'New business',
      acc: '',
      bu: '',
      cap: '',
      est: '',
      cp: '',
      bur: '',
      src: null,
      ...rest,
    };
    c.vs = (vsIn ?? [{}]).map((v, i) => ({
      on: [],
      off: [],
      odc: fixedAdditionalNotes(odcDefaults()),
      ...v,
      n: v.n ?? i + 1,
      state: v.state ?? 'Draft',
      bench: v.bench ?? 5,
      by: v.by ?? c.est,
      ts: v.ts ?? T(30),
      savedSig: v.savedSig ?? null,
      savedRes: v.savedRes ?? null,
    })) as PricingCase['vs'];
    cases.push(c);
    return c;
  };

  const E = (c: PricingCase, h: number, who: string, type: string, txt: string, v = '') => {
    c.ev.push({ ts: T(h), who, type, txt, v });
  };

  const on1 = [R(['Analytics', 'Lead Analyst', '10+ yrs', 1, 6, 80]), R(['Analytics', 'Analyst', '3–5 yrs', 2, 6, 100])];
  const off1 = [
    R(['Data Engineering', 'Senior Engineer', '6–9 yrs', 2, 6, 100]),
    R(['Data Engineering', 'Engineer', '3–5 yrs', 3, 6, 100]),
    R(['BI', 'BI Developer', '3–5 yrs', 2, 5, 90]),
  ];

  let c = mk({
    id: 'PC-101',
    opp: 'Retail Demand Insights',
    oppId: 'OPP-7101',
    prop: 'PR-2026-101',
    acc: 'Northwind Retail',
    bu: 'BU-1',
    cap: 'Analytics',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 380000,
    status: 'Requested',
    stage: 'Qualify',
      vs: [{ on: [R(['Analytics', 'Analyst', '3–5 yrs', 2, 6, 100])], off: [] }],
  });
  E(c, 6, 'External intake (demo)', 'Request', 'Pricing request received from external intake — synthetic');

  mk({ id: 'PC-102', opp: 'Supply Chain Analytics Platform', oppId: 'OPP-7102', prop: 'PR-2026-102', acc: 'Globex Logistics', bu: 'BU-2', cap: 'Data Engineering', est: 'Aarav Rao', cp: 'Priya Menon', bur: 'Neha Kapoor', src: 640000, vs: [{ on: clone(on1), off: clone(off1) }] });
  E(cases[1], 50, 'External intake (demo)', 'Request', 'Pricing request received');
  E(cases[1], 30, 'Aarav Rao', 'Draft', 'Draft estimate created', 'V1');
  E(cases[1], 5, 'Aarav Rao', 'Draft', 'Draft saved — onshore and offshore rows complete', 'V1');

  mk({
    id: 'PC-103',
    opp: 'GenAI Knowledge Assistant',
    oppId: 'OPP-7103',
    prop: 'PR-2026-103',
    acc: 'Initech Insurance',
    bu: 'BU-3',
    cap: 'AI/ML',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 520000,
    model: 'Time & Material',
    vs: [
      {
        on: [R(['AI/ML', 'Data Scientist', '6–9 yrs', 1, 6, 100])],
        off: [
          R(['AI/ML', 'ML Engineer', '3–5 yrs', 2, 6, 100]),
          R(['AI/ML', 'Principal', '10+ yrs', 1, 4, 50], 'Rate not in master — missing'),
        ],
      },
    ],
  });
  E(cases[2], 40, 'External intake (demo)', 'Request', 'Pricing request received');
  E(cases[2], 8, 'Aarav Rao', 'Draft', 'Draft saved with an unresolved missing rate', 'V1');

  mk({
    id: 'PC-104',
    opp: 'Customer 360 Migration',
    oppId: 'OPP-7104',
    prop: 'PR-2026-104',
    acc: 'Acme Consumer Products',
    bu: 'BU-1',
    cap: 'Data Engineering',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 710000,
    status: 'Submitted for BU Approval',
    vs: [{ on: clone(on1), off: clone(off1), state: 'Submitted' }],
    route: { pol: 'meets', snap: 'Policy demo v1', steps: [{ role: 'BU', who: 'Neha Kapoor', dec: null }] },
  });
  E(cases[3], 60, 'External intake (demo)', 'Request', 'Pricing request received');
  E(cases[3], 30, 'Aarav Rao', 'Draft', 'Draft saved', 'V1');
  E(cases[3], 3, 'Aarav Rao', 'Submitted', 'Submitted for BU approval — meets configured policy (synthetic routing)', 'V1');

  mk({
    id: 'PC-105',
    opp: 'Data Lake Modernisation',
    oppId: 'OPP-7105',
    prop: 'PR-2026-105',
    acc: 'Globex Logistics',
    bu: 'BU-2',
    cap: 'Data Engineering',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    fin: 'External Finance tier',
    src: 880000,
    status: 'Escalated to Finance — outside this demo',
    stage: 'Negotiate',
    vs: [{ on: clone(on1), off: clone(off1), state: 'Submitted', bench: 14 }],
    route: {
      pol: 'exception',
      snap: 'Policy demo v1',
      steps: [
        { role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Scope and staffing pyramid acceptable; forwarding for margin exception.', ts: T(20) } },
        { role: 'Finance', who: 'External Finance tier', dec: null },
      ],
    },
  });
  E(cases[4], 70, 'Aarav Rao', 'Draft', 'Draft saved', 'V1');
  E(cases[4], 40, 'Aarav Rao', 'Submitted', 'Submitted — exception route (synthetic): BU → Finance', 'V1');
  E(cases[4], 20, 'Neha Kapoor', 'Decision', 'BU Head approved and sent to next reviewer: “Scope and staffing pyramid acceptable; forwarding for margin exception.”', 'V1');

  mk({
    id: 'PC-106',
    opp: 'Enterprise BI Consolidation',
    oppId: 'OPP-7106',
    prop: 'PR-2026-106',
    acc: 'Initech Insurance',
    bu: 'BU-3',
    cap: 'BI',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    fin: 'External Finance tier',
    exec: 'External CEO tier',
    src: 1200000,
    status: 'Escalated to CEO — outside this demo',
    stage: 'Negotiate',
    vs: [
      {
        on: [R(['BI', 'BI Lead', '10+ yrs', 3, 8, 100]), R(['Analytics', 'Lead Analyst', '6–9 yrs', 2, 8, 100])],
        off: [R(['BI', 'BI Developer', '3–5 yrs', 4, 8, 100])],
        state: 'Submitted',
        bench: 12,
      },
    ],
    route: {
      pol: 'exception',
      snap: 'Policy demo v1',
      steps: [
        { role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Approved, margin below demo floor.', ts: T(50) } },
        { role: 'Finance', who: 'External Finance tier', dec: { d: 'Approved', reason: 'Margin exception supported by multi-year scope.', ts: T(24) } },
        { role: 'Executive', who: 'External CEO tier', dec: null },
      ],
    },
  });
  E(cases[5], 90, 'Aarav Rao', 'Submitted', 'Submitted — exception route (synthetic): BU / external Finance or CEO tier', 'V1');
  E(cases[5], 50, 'Neha Kapoor', 'Decision', 'BU approved: “Approved, margin below demo floor.”', 'V1');
  E(cases[5], 24, 'External Finance tier', 'Decision', 'Finance approved: “Margin exception supported by multi-year scope.”', 'V1');

  mk({
    id: 'PC-108',
    opp: 'Marketing Mix Model',
    oppId: 'OPP-7108',
    prop: 'PR-2026-108',
    acc: 'Northwind Retail',
    bu: 'BU-1',
    cap: 'AI/ML',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 300000,
    status: 'Rework Required',
    vs: [{ on: [R(['AI/ML', 'Data Scientist', '3–5 yrs', 2, 5, 100])], off: [R(['AI/ML', 'ML Engineer', '3–5 yrs', 2, 5, 100])], state: 'Returned' }],
    route: { pol: 'meets', snap: 'Policy demo v1', steps: [{ role: 'BU', who: 'Neha Kapoor', dec: { d: 'Returned', reason: 'Add a QA role and revisit the senior mix.', ts: T(4) } }] },
  });
  E(cases[cases.length - 1], 40, 'Aarav Rao', 'Submitted', 'Submitted for BU approval', 'V1');
  E(cases[cases.length - 1], 4, 'Neha Kapoor', 'Decision', 'BU returned for rework: “Add a QA role and revisit the senior mix.”', 'V1');

  mk({
    id: 'PC-107',
    opp: 'Finance Reporting Automation',
    oppId: 'OPP-7107',
    prop: 'PR-2026-107',
    acc: 'Acme Consumer Products',
    bu: 'BU-1',
    cap: 'Analytics',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    fin: 'External Finance tier',
    src: 450000,
    status: 'Approved',
    stage: 'Closed Won (source)',
    vs: [{ on: clone(on1), off: clone(off1), state: 'Approved' }],
    route: { pol: 'meets', snap: 'Policy demo v1', steps: [{ role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Meets policy.', ts: T(10) } }] },
    quote: 'rev',
  });
  E(cases[cases.length - 1], 80, 'Aarav Rao', 'Submitted', 'Submitted for BU approval', 'V1');
  E(cases[cases.length - 1], 10, 'Neha Kapoor', 'Decision', 'BU approved: “Meets policy.” Final quote recorded (demo).', 'V1');

  mk({
    id: 'PC-109',
    opp: 'Order-to-Cash Analytics',
    oppId: 'OPP-7109',
    prop: 'PR-2026-109',
    acc: 'Globex Logistics',
    bu: 'BU-2',
    cap: 'Analytics',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 560000,
    status: 'Revision Requested',
    type: 'Revision',
    vs: [
      { on: clone(on1), off: clone(off1), state: 'Approved' },
      { on: [...clone(on1), R(['Analytics', 'Senior Analyst', '3–5 yrs', 1, 4, 100], 'Added per client revision')], off: clone(off1), state: 'Draft', n: 2 },
    ],
    route: { pol: 'meets', snap: 'Policy demo v1', steps: [{ role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Meets policy.', ts: T(200) } }], ver: 1 },
    quote: 'rev',
  });
  const pc109 = cases[cases.length - 1];
  E(pc109, 260, 'Aarav Rao', 'Submitted', 'V1 submitted for BU approval', 'V1');
  E(pc109, 200, 'Neha Kapoor', 'Decision', 'BU approved V1: “Meets policy.”', 'V1');
  E(pc109, 12, 'External intake (demo)', 'Revision', 'Client revision received externally — added scope (synthetic context)', 'V2');
  E(pc109, 6, 'Aarav Rao', 'Draft', 'Revised draft V2 created under the same opportunity and proposal', 'V2');

  mk({
    id: 'PC-110',
    opp: 'Voice Analytics POC',
    oppId: 'OPP-7110',
    prop: 'PR-2026-110',
    acc: 'Initech Insurance',
    bu: 'BU-3',
    cap: 'AI/ML',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 240000,
    vs: [
      {
        on: [R(['Analytics', 'Analyst', '3–5 yrs', 1, 4, 100])],
        off: [R(['AI/ML', 'Principal', '10+ yrs', 1, 4, 60], 'Speech specialist — cost missing')],
      },
    ],
    hr: {
      assigned: ['HR SPOC 1', 'HR SPOC 2'],
      req: { role: 'Principal · AI/ML', exp: '10+ yrs', skill: 'Speech / ASR specialist', loc: 'Offshore (India)' },
      resp: { 'HR SPOC 1': { rate: 27.5, assump: 'Market band for senior speech specialists; excludes relocation.', ts: T(5) }, 'HR SPOC 2': null },
    },
  });
  const pc110 = cases[cases.length - 1];
  E(pc110, 30, 'External intake (demo)', 'Request', 'Pricing request received');
  E(pc110, 12, 'Aarav Rao', 'HR request', 'Missing-cost request sent to HR SPOC 1 and HR SPOC 2 (demo scenario)', 'V1');
  E(pc110, 5, 'HR SPOC 1', 'HR response', 'HR SPOC 1 submitted a private response');

  mk({
    id: 'PC-111',
    opp: 'Annual Platform Renewal FY27',
    oppId: 'OPP-7111',
    prop: 'PR-2026-111',
    acc: 'Acme Consumer Products',
    bu: 'BU-1',
    cap: 'Data Engineering',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    fin: 'External Finance tier',
    exec: 'External CEO tier',
    src: 970000,
    status: 'Escalated to CEO — outside this demo',
    type: 'Renewal',
    vs: [{ on: clone(on1), off: clone(off1), state: 'Submitted', bench: 12 }],
    route: {
      pol: 'exception',
      snap: 'Policy demo v1',
      steps: [
        { role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Renewal scope unchanged.', ts: T(70) } },
        { role: 'Finance', who: 'External Finance tier', dec: { d: 'Approved', reason: 'Reviewed pending COLA policy.', ts: T(40) } },
        { role: 'Executive', who: 'External CEO tier', dec: null },
      ],
    },
  });
  const pc111 = cases[cases.length - 1];
  E(pc111, 100, 'Aarav Rao', 'Submitted', 'Renewal submitted — exception route (synthetic)', 'V1');
  E(pc111, 70, 'Neha Kapoor', 'Decision', 'BU approved: “Renewal scope unchanged.”', 'V1');
  E(pc111, 40, 'External Finance tier', 'Decision', 'Finance approved: “Reviewed pending COLA policy.”', 'V1');

  mk({
    id: 'PC-112',
    opp: 'Churn Prediction Pilot',
    oppId: 'OPP-7112',
    prop: 'PR-2026-112',
    acc: 'Northwind Retail',
    bu: 'BU-1',
    cap: 'AI/ML',
    est: 'Aarav Rao',
    cp: 'Priya Menon',
    bur: 'Neha Kapoor',
    src: 260000,
    status: 'Approved',
    vs: [{ on: clone(on1), off: [R(['AI/ML', 'ML Engineer', '6–9 yrs', 2, 5, 100])], state: 'Approved' }],
    route: { pol: 'meets', snap: 'Policy demo v1', steps: [{ role: 'BU', who: 'Neha Kapoor', dec: { d: 'Approved', reason: 'Meets policy.', ts: T(100) } }] },
    quote: 'rev',
  });
  const pc112 = cases[cases.length - 1];
  E(pc112, 130, 'Aarav Rao', 'Submitted', 'Submitted for BU approval', 'V1');
  E(pc112, 100, 'Neha Kapoor', 'Decision', 'BU approved: “Meets policy.” Final quote recorded (demo).', 'V1');

  for (const pc of cases) {
    pc.ev.unshift({
      ts: T(300),
      who: 'System (demo)',
      type: 'Created',
      txt: 'Case created from synthetic source opportunity ' + pc.oppId,
      v: '',
    });
    for (const v of pc.vs) {
      v.savedSig = versionSig(v);
      const t = totals(v.on, v.off, v.bench, v.odc, !!v.legacyODC, Number(v.legacyAdditionalCost) || 0);
      v.savedRes = { cost: t.cost, rev: t.rev, cm: t.cm, ts: T(1) };
      ensureScenarioBase(pc, v);
      scenarioIdentity(v);
    }
    if (pc.quote === 'rev') {
      const v = pc.vs[pc.vs.length - 1];
      const x = totals(v.on, v.off, v.bench, v.odc, !!v.legacyODC, Number(v.legacyAdditionalCost) || 0);
      pc.quote = x.rev;
    }
  }

  const pc101 = cases.find((x) => x.id === 'PC-101');
  const v101 = pc101?.vs[0];
  if (pc101 && v101 && pc101.status === 'Requested' && v101.on.length <= 1) {
    v101.on = [R(['Analytics', 'Analyst', '3–5 yrs', 2, 6, 100])];
  }

  const N = (to: string, txt: string, caseId: string, anchor: string, h: number) => ({
    id: newRowId(),
    to,
    txt,
    caseId,
    anchor,
    ts: T(h),
    read: false,
  });

  const db = {
    cases,
    notifs: [
      N('Aarav Rao', 'PC-108 returned for rework by BU Head', 'PC-108', 'sec-rev', 4),
      N('Aarav Rao', 'PC-109 revision request received — revised draft V2 ready', 'PC-109', 'sec-eff', 6),
      N('Aarav Rao', 'HR SPOC 1 responded on PC-110', 'PC-110', 'sec-rev', 5),
      N('Priya Menon', 'PC-107 pricing approved — final result available', 'PC-107', 'sec-fin', 10),
      N('Priya Menon', 'PC-104 progress: submitted for BU approval', 'PC-104', 'sec-rev', 3),
      N('Priya Menon', 'PC-101 started: pricing request received', 'PC-101', 'sec-sum', 6),
      N('Neha Kapoor', 'PC-104 awaiting your BU review', 'PC-104', 'sec-rev', 3),
      N('External Finance tier', 'PC-105 awaiting your Finance review', 'PC-105', 'sec-rev', 20),
      N('External CEO tier', 'PC-106 awaiting your external CEO approval', 'PC-106', 'sec-rev', 24),
      N('External CEO tier', 'PC-111 renewal awaiting external CEO approval', 'PC-111', 'sec-rev', 40),
      N('Aarav Rao', 'PC-103 has a missing master rate', 'PC-103', 'r-Offshore-1', 8),
      N('HR SPOC 2', 'PC-110: missing-cost response needed', 'PC-110', 'sec-rev', 12),
    ],
    costPerm: {
      ...Object.fromEntries(USERS.map((u) => [u.id, u.cost])),
      saleslead: true,
    },
    policy: { v: 1, cm: 0.45, finance: 0.35, ceo: 0.25 },
    adminLog: [],
    importLog: [],
    cola: [
      { region: 'Americas', pct: 3.5, by: 'Admin / EVP', effective: '2026-01-01', annual: 'Yes' },
      { region: 'EMEA', pct: 2.8, by: 'Admin / EVP', effective: '2026-01-01', annual: 'Yes' },
    ],
  };
  return enrichDeckDatabase(db);
}

export const PREVIEW_STORAGE_KEY = 'pt-deck-workflow-2';