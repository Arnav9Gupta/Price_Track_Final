import { USERS } from '../domain/constants';
import { odcDefaults } from '../domain/odc';
import type { AppDatabase, PricingCase, Version, WorkCopy } from '../domain/types';

export function seedMinimalCase() {
  const user = USERS.find((u) => u.id === 'aarav') ?? USERS[0];
  const v: Version = {
    n: 2,
    state: 'Working Draft',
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
    status: 'Approved',
    vs: [v],
    ev: [],
    quote: 686_545,
    route: null,
  };
  const work: WorkCopy = { on: [], off: [], bench: 0, odc: odcDefaults(), legacyODC: false, legacyAdditionalCost: 0 };
  const db: AppDatabase = { cases: [c], notifs: [], costPerm: {}, policy: { v: 1, cm: 0.5 }, adminLog: [], importLog: [] };
  return { c, v, work, user, db };
}