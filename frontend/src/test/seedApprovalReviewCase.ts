import { USERS } from '../domain/constants';
import { odcDefaults } from '../domain/odc';
import type { AppDatabase, ApprovalRoute, DemoUser, PricingCase, Version } from '../domain/types';

export function seedApprovalReviewCase(overrides?: {
  status?: string;
  route?: ApprovalRoute | null;
  userId?: string;
}) {
  const user =
    USERS.find((u) => u.id === (overrides?.userId ?? 'neha')) ??
    USERS[0];
  const route: ApprovalRoute =
    overrides?.route ??
    ({
      ver: 2,
      steps: [
        { role: 'BU', who: 'Neha Kapoor', dec: null },
        { role: 'SalesLead', who: 'Sales Lead', dec: null },
      ],
    } as ApprovalRoute);
  const v: Version = {
    n: 2,
    state: 'Submitted',
    on: [],
    off: [],
    bench: 0,
    by: 'Test',
    ts: new Date().toISOString(),
    savedSig: null,
    savedRes: null,
    odc: odcDefaults(),
  };
  const c: PricingCase = {
    id: 'case-1',
    opp: 'Test Opp',
    oppId: 'OPP-1',
    prop: 'P-1',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: '—',
    cp: '—',
    bur: '—',
    src: 600_000,
    status: overrides?.status ?? 'Submitted for BU Approval',
    vs: [v],
    ev: [],
    quote: 500_000,
    route,
  };
  const db: AppDatabase = {
    cases: [c],
    notifs: [],
    costPerm: {},
    policy: { v: 1, cm: 0.5 },
    adminLog: [],
    importLog: [],
  };
  return { c, v, user, db };
}

export function viewerUser(): DemoUser {
  return USERS.find((u) => u.id === 'aarav') ?? USERS[0];
}