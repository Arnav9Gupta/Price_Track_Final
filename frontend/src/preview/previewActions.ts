import { AWAIT, STEP_STATUS, TYPES, USERS, VALUE_POLICY } from '../domain/constants';
import { isRenewal } from '../domain/deckHelpers';
import { costMasterKey, lookup } from '../domain/calc';
import { stampMandatoryCola, totalsWithRenewalCola, validRegionalPct } from '../domain/renewalCola';
import { APPROVAL_STATUS, valueApprovalPlan, valueApprovalSteps, valueRoleLabel } from '../domain/valueApproval';
import { totals, versionSig } from '../domain/calc';
import { clone, newRowId, T } from '../domain/format';
import { previewLocalDay } from '../domain/renewalAlerts';
import { fixedAdditionalNotes, odcDefaults, odcNumber, odcResult, rHasInput } from '../domain/odc';
import { activeStep, canEditCase, latest, myStep } from '../domain/permissions';
import {
  ensureScenarioBase,
  makeScenario,
  scenarioFingerprint,
  scenarioIdentity,
  scenarioInputs,
  workSig,
} from '../domain/scenario';
import type { AppDatabase, PricingCase, UiState, WorkCopy } from '../domain/types';

export function findCase(db: AppDatabase, id: string) {
  return db.cases.find((c) => c.id === id);
}

export function pushPreviewNotification(
  db: AppDatabase,
  to: string,
  txt: string,
  caseId: string,
  anchor: string,
): void {
  if (!to) return;
  db.notifs.unshift({
    id: newRowId(),
    to,
    txt,
    caseId,
    anchor,
    ts: new Date().toISOString(),
    read: false,
  });
}

export function viewVersion(c: PricingCase, open: UiState['open']) {
  return c.vs.find((v) => v.n === open?.v) || latest(c);
}

export function resOf(c: PricingCase, v: ReturnType<typeof viewVersion>, db?: AppDatabase) {
  const work = {
    on: v.on,
    off: v.off,
    bench: v.bench,
    odc: v.odc || odcDefaults(),
    legacyODC: !!v.legacyODC,
    legacyAdditionalCost: Number(v.legacyAdditionalCost) || 0,
  };
  const t = isRenewal(c) ? totalsWithRenewalCola(c, v, work, db) : totals(work.on, work.off, work.bench, work.odc, work.legacyODC, work.legacyAdditionalCost, db);
  return {
    cost: t.cost,
    rev: t.rev,
    cm: t.cm,
    ts: T(1),
    odc: t.odc?.cost ?? null,
    odcIncomplete: (t.odc?.missing.length ?? 0) > 0 && !t.odc?.legacy,
  };
}

export function openCaseWork(c: PricingCase, v: ReturnType<typeof viewVersion>): WorkCopy {
  return {
    on: clone(v.on),
    off: clone(v.off),
    bench: v.bench,
    odc: clone(v.odc || odcDefaults()),
    legacyODC: !!v.legacyODC,
    legacyAdditionalCost: Number(v.legacyAdditionalCost) || 0,
  };
}

export function saveDraft(
  db: AppDatabase,
  ui: UiState,
  setUi: (patch: Partial<UiState>) => void,
  persist: (db: AppDatabase) => void,
): void {
  if (!ui.open || !ui.work) return;
  const c = findCase(db, ui.open.id);
  if (!c) return;
  const v = latest(c);
  stampMandatoryCola(db, c, v);
  v.on = clone(ui.work.on);
  v.off = clone(ui.work.off);
  v.bench = ui.work.bench;
  v.odc = fixedAdditionalNotes(clone(ui.work.odc));
  v.legacyODC = !!ui.work.legacyODC;
  v.legacyAdditionalCost = Number(ui.work.legacyAdditionalCost) || 0;
  v.savedSig = versionSig(v);
  v.savedRes = resOf(c, v, db);
  if (c.status === 'Requested') c.status = 'In Progress';
  c.ev.push({ ts: new Date().toISOString(), who: USERS.find((u) => u.id === ui.uid)!.name, type: 'Draft', txt: 'Draft saved (Preview Only · local)', v: 'V' + v.n });
  persist(db);
  setUi({ dirty: false });
}

export function freezeDraftCosts(db: AppDatabase, c: PricingCase) {
  const v = latest(c);
  for (const [side, rows] of [
    ['Onshore', v.on],
    ['Offshore', v.off],
  ] as const) {
    for (const r of rows) {
      if (r.hrValidated || r.scenarioPinnedRate) continue;
      const entry = db.costMaster?.[costMasterKey(side, r.cat, r.role, r.exp)];
      if (!entry) continue;
      const m = r.rateSnapshot || lookup(side, r.cat, r.role, r.exp, db);
      if (!m) continue;
      r.rateSnapshot = {
        cost: entry.cost,
        price: m.price,
        v: {
          ...m.v,
          ctc: Math.round(entry.cost * 2080),
          c1: side === 'Onshore' ? entry.cost : (m.v?.c1 ?? m.price ?? 0),
          rph: side === 'Offshore' ? entry.cost : (m.v?.rph ?? m.price ?? 0),
        },
      };
      r.rateKey = [r.cat, r.role, r.exp].join('|');
    }
  }
}

export function submitCase(
  db: AppDatabase,
  ui: UiState,
  persist: (db: AppDatabase) => void,
): string | null {
  if (!ui.open || !ui.work) return 'No open case';
  const c = findCase(db, ui.open.id);
  if (!c) return 'Case missing';
  const v = latest(c);
  stampMandatoryCola(db, c, v);
  v.on = clone(ui.work.on);
  v.off = clone(ui.work.off);
  v.bench = ui.work.bench;
  v.odc = clone(ui.work.odc);
  freezeDraftCosts(db, c);
  const planMeta = valueApprovalPlan(c, v);
  if (!planMeta.roles.length) return planMeta.text;
  const steps = valueApprovalSteps(c, v);
  c.route = {
    policyKind: 'value-gm',
    pol: 'value-gm',
    ver: v.n,
    snap: JSON.stringify(VALUE_POLICY),
    amount: c.src,
    gm: v.gm ?? null,
    steps,
  };
  c.status = APPROVAL_STATUS[steps[0].role] || 'Submitted for BU Approval';
  v.state = 'Submitted';
  v.lifecycle = 'Pending approval';
  v.savedSig = versionSig(v);
  v.savedRes = resOf(c, v, db);
  c.stageSince = new Date().toISOString();
  const who = USERS.find((u) => u.id === ui.uid)!.name;
  c.ev.push({
    ts: c.stageSince,
    who,
    type: 'Submitted',
    txt: `${c.status} (Preview Only — value + GM routing)`,
    v: 'V' + v.n,
  });
  persist(db);
  return null;
}

export function saveAdditionalCosts(
  db: AppDatabase,
  ui: UiState,
  setUi: (patch: Partial<UiState>) => void,
  persist: (db: AppDatabase) => void,
): string | null {
  if (!ui.open || !ui.work) return 'No open case';
  const draft = ui.additionalDraft ?? ui.work.odc;
  const result = odcResult(draft);
  if (result.missing.length) return 'Complete the entered values for incomplete rows.';
  ui.work.odc = clone(draft);
  ui.work.legacyODC = false;
  ui.work.legacyAdditionalCost = 0;
  const c = findCase(db, ui.open.id);
  if (!c) return 'Case missing';
  const v = latest(c);
  v.odc = clone(draft);
  v.savedSig = versionSig(v);
  v.savedRes = resOf(c, v, db);
  c.ev.push({
    ts: new Date().toISOString(),
    who: USERS.find((u) => u.id === ui.uid)!.name,
    type: 'Additional Costs',
    txt: 'Additional Costs Saved (Preview Only)',
    v: 'V' + v.n,
  });
  persist(db);
  setUi({ additionalDraft: clone(draft), dirty: workSig(ui.work) !== versionSig(v) });
  return null;
}

export function saveScenario(
  db: AppDatabase,
  ui: UiState,
  persist: (db: AppDatabase) => void,
): string | null {
  if (!ui.open || !ui.work) return null;
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = viewVersion(c, ui.open);
  const user = USERS.find((u) => u.id === ui.uid)!;
  if (!canEditCase(c, user, ui.open.v)) return 'Read-only';
  scenarioIdentity(v);
  const base = ensureScenarioBase(c, v);
  const candidate = makeScenario(c, v, ui.work);
  const fp = scenarioFingerprint(candidate.inputs);
  if (base && fp === scenarioFingerprint(base.inputs)) return 'No changes vs Base Scenario.';
  const dup = v.scenarios?.find((s) => scenarioFingerprint(s.inputs) === fp);
  if (dup) return 'Duplicate scenario.';
  candidate.scenarioId = v.scenarioNext ?? 1;
  v.scenarioNext = (v.scenarioNext ?? 1) + 1;
  v.scenarios = [...(v.scenarios || []), candidate];
  persist(db);
  return null;
}

export function applyScenario(
  db: AppDatabase,
  ui: UiState,
  index: number,
  setUi: (patch: Partial<UiState>) => void,
): void {
  if (!ui.open || !ui.work) return;
  const c = findCase(db, ui.open.id);
  if (!c) return;
  const v = viewVersion(c, ui.open);
  const snap = index === -1 ? ensureScenarioBase(c, v) : v.scenarios?.[index];
  if (!snap) return;
  const x = snap.inputs;
  setUi({
    work: {
      on: clone(x.on),
      off: clone(x.off),
      bench: x.bench,
      odc: clone(x.odc),
      legacyODC: x.legacyODC,
      legacyAdditionalCost: Number(x.legacyAdditionalCost) || 0,
    },
    dirty: true,
    appliedScenario: { caseId: c.id, version: v.n, id: index === -1 ? 'base' : snap.scenarioId! },
  });
}

export function decide(
  db: AppDatabase,
  ui: UiState,
  d: 'Approved' | 'Returned',
  reason: string,
  persist: (db: AppDatabase) => void,
): boolean {
  if (!ui.open) return false;
  const c = findCase(db, ui.open.id);
  if (!c || !c.route) return false;
  const user = USERS.find((u) => u.id === ui.uid)!;
  const step = myStep(c, user);
  if (!step) return false;
  if (d === 'Returned' && !reason.trim()) return false;
  const nx = c.route.steps.find((x, i) => !x.dec && x !== step && c.route!.steps.indexOf(x) > c.route!.steps.indexOf(step));
  step.dec = { d, reason: reason.trim() || 'Approved.', ts: new Date().toISOString() };
  const v = latest(c);
  if (d === 'Returned') {
    c.status = 'Rework Required';
    v.state = 'Returned';
    v.lifecycle = 'Draft';
    c.quote = null;
  } else if (nx) {
    c.status = APPROVAL_STATUS[nx.role] || STEP_STATUS[nx.role] || AWAIT[0];
    v.state = 'Submitted';
    v.lifecycle = 'Pending approval';
  } else {
    c.status = 'Approved';
    v.state = 'Approved';
    v.lifecycle = 'Approved';
    const t = totals(v.on, v.off, v.bench, v.odc, !!v.legacyODC, Number(v.legacyAdditionalCost) || 0, db);
    c.quote = t.rev;
  }
  c.ev.push({
    ts: new Date().toISOString(),
    who: user.name,
    type: 'Decision',
    txt: `${valueRoleLabel(step.role)} ${d === 'Returned' ? 'returned for rework' : nx ? 'approved and sent to next reviewer' : 'approved'} (Preview Only)`,
    v: 'V' + v.n,
  });
  persist(db);
  return true;
}

export function addResourceRow(work: WorkCopy, side: 'Onshore' | 'Offshore'): WorkCopy {
  const row = { id: newRowId(), cat: '', role: '', exp: '', ppl: '', mo: '', bill: '100', covered: 'No', notes: '' };
  return side === 'Onshore' ? { ...work, on: [...work.on, row] } : { ...work, off: [...work.off, row] };
}

export function reviseCase(db: AppDatabase, ui: UiState, persist: (db: AppDatabase) => void, userName: string): void {
  if (!ui.open) return;
  const c = findCase(db, ui.open.id);
  if (!c) return;
  const snap = clone(latest(c));
  const n: (typeof c.vs)[0] = {
    ...clone(snap),
    n: c.vs.length + 1,
    state: 'Draft',
    savedSig: null,
    savedRes: null,
  };
  c.vs.push(n);
  c.route = null;
  c.quote = null;
  c.status = c.type === 'Revision' ? 'Revision Requested' : 'In Progress';
  c.type = c.oppType === TYPES[0] || isRenewal(c) ? 'Renewal' : 'New business';
  if (isRenewal(c)) {
    stampMandatoryCola(db, c, n, true);
    n.savedSig = versionSig(n);
    n.savedRes = resOf(c, n, db);
  }
  c.ev.push({
    ts: new Date().toISOString(),
    who: userName,
    type: 'Approval invalidation',
    txt: 'New version requires fresh approval. Earlier version and its decision remain historical.',
    v: 'V' + n.n,
  });
  persist(db);
}

export function persistRegionalCola(
  db: AppDatabase,
  colaIndex: number,
  pct: number | null,
  persist: () => void,
  updatedBy?: string,
  setUiOnNewDraft?: (caseId: string, version: number) => void,
): string | null {
  const master = db.cola?.[colaIndex];
  if (!master) return 'Region not found';
  if (pct !== null && (!Number.isFinite(pct) || pct < 0 || pct > 100)) {
    return 'Enter a COLA percentage between 0 and 100';
  }
  const priorPct = master.pct;
  if (priorPct === pct) return null;

  master.pct = pct;
  if (updatedBy) {
    master.by = updatedBy;
    master.effective = previewLocalDay();
    db.adminLog.push(`${new Date().toISOString()} — ${updatedBy} updated ${master.region} COLA to ${pct ?? 'pending'}%`);
  }

  for (const c of db.cases) {
    if (!isRenewal(c) || c.region !== master.region) continue;
    let v = latest(c);
    const oldPct =
      v.renewal?.decision === 'applied' ? Number(v.renewal.appliedPct) || 0 : Number(v.colaSnapshot?.pct) || 0;
    const masterPct = master.pct;
    const needsNewDraft = v.state !== 'Draft' && (!validRegionalPct(masterPct) || oldPct !== masterPct);

    if (needsNewDraft) {
      const prior = v;
      if (c.route) prior.approvalSnapshot = clone(c.route);
      const newV: (typeof c.vs)[0] = {
        ...clone(prior),
        n: prior.n + 1,
        state: 'Draft',
        lifecycle: 'Draft',
        by: c.est,
        ts: new Date().toISOString(),
        approvalSnapshot: null,
        savedRes: null,
        savedSig: null,
        colaReviewNotified: false,
      };
      newV.on = newV.on.map((r) => ({ ...r, id: newRowId() }));
      newV.off = newV.off.map((r) => ({ ...r, id: newRowId() }));
      c.vs.push(newV);
      c.route = null;
      c.quote = null;
      c.status = 'In Progress';
      c.ev.push({
        who: 'System',
        type: 'Regional COLA',
        txt: `Automatic regional COLA policy created draft V${newV.n}; V${prior.n} and its saved decisions remain unchanged.`,
        ts: new Date().toISOString(),
        v: 'V' + newV.n,
      });
      v = newV;
      setUiOnNewDraft?.(c.id, newV.n);
    }

    stampMandatoryCola(db, c, v, true);
    v.savedSig = versionSig(v);
    v.savedRes = resOf(c, v, db);
    c.ev.push({
      who: 'System',
      type: 'Regional COLA',
      txt: `${c.region} COLA configured at ${master.pct ?? 'pending'}% for V${v.n}.`,
      ts: new Date().toISOString(),
      v: 'V' + v.n,
    });
    if (isRenewal(c) && v.mandatoryCola && v.renewal?.review === 'Pending' && !v.colaReviewNotified) {
      pushPreviewNotification(
        db,
        c.cp,
        `${c.id}: regional COLA is now configured. Review V${v.n}.`,
        c.id,
        'sec-eff',
      );
      v.colaReviewNotified = true;
    }
  }
  persist();
  return null;
}

export function markRenewalColaReviewed(db: AppDatabase, caseId: string, who: string, persist: () => void): string | null {
  const c = findCase(db, caseId);
  if (!c) return 'Case missing';
  const v = latest(c);
  if (!isRenewal(c) || v.renewal?.review !== 'Pending') return 'No pending COLA review';
  v.renewal = { ...v.renewal, review: 'Reviewed' };
  c.ev.push({
    ts: new Date().toISOString(),
    who,
    type: 'Renewal review',
    txt: 'Client Partner reviewed the applied regional COLA.',
    v: 'V' + v.n,
  });
  persist();
  return null;
}

export function requestRenewalColaException(
  db: AppDatabase,
  caseId: string,
  user: import('../domain/types').DemoUser,
  persist: () => void,
): string {
  const c = findCase(db, caseId);
  if (!c) return 'Case missing';
  const v = latest(c);
  if (v.mandatoryCola) return 'Regional COLA is mandatory and included automatically.';
  if (!['cp', 'est'].includes(user.cls)) return 'Not permitted for your role.';
  v.renewal = {
    ...v.renewal,
    decision: 'exception-pending',
    appliedPct: 0,
    review: 'Not requested',
    exception: {
      status: 'Pending',
      requestedBy: user.name,
      requestedAt: new Date().toISOString(),
      version: v.n,
      approver: c.bur,
    },
  };
  c.ev.push({
    who: user.name,
    ts: new Date().toISOString(),
    type: 'COLA exception',
    txt: 'No-COLA approval requested from BU Head only.',
    v: 'V' + v.n,
  });
  persist();
  return 'COLA exception requested (Preview Only)';
}

export function colaWaiverDecision(
  db: AppDatabase,
  ui: UiState,
  decision: 'Approved' | 'Returned',
  who: string,
  persist: () => void,
): string | null {
  if (!ui.open) return 'No open case';
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = viewVersion(c, ui.open);
  const ex = v.renewal?.exception;
  if (who !== c.bur || v.n !== latest(c).n || ex?.status !== 'Pending') return 'Not authorized';
  ex.status = decision;
  ex.decidedBy = who;
  ex.decidedAt = new Date().toISOString();
  v.renewal = {
    ...v.renewal,
    decision: decision === 'Approved' ? 'waived' : 'pending',
    appliedPct: 0,
  };
  v.savedRes = resOf(c, v, db);
  c.ev.push({
    who,
    ts: new Date().toISOString(),
    type: 'COLA exception decision',
    txt: `${decision}: no-COLA request for V${v.n}; BU Head decision only.`,
    v: 'V' + v.n,
  });
  persist();
  return null;
}

export function recordColaNote(db: AppDatabase, ui: UiState, persist: (db: AppDatabase) => void, userName: string) {
  if (!ui.open) return;
  const c = findCase(db, ui.open.id);
  if (!c) return;
  c.ev.push({
    ts: new Date().toISOString(),
    who: userName,
    type: 'COLA review',
    txt: 'COLA review noted by Finance configuration — no uplift applied (policy unconfirmed)',
    v: 'V' + latest(c).n,
  });
  persist(db);
}

export function deleteScenarioAt(
  db: AppDatabase,
  ui: UiState,
  index: number,
  persist: (db: AppDatabase) => void,
): string | null {
  if (!ui.open) return 'No open case';
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = viewVersion(c, ui.open);
  if (!v.scenarios?.[index]) return 'Scenario missing';
  if (v.baseScenarioDeleted) return 'Base scenario was removed — cannot delete further without policy review.';
  v.scenarios = v.scenarios.filter((_, i) => i !== index);
  scenarioIdentity(v);
  persist(db);
  return null;
}

export function deleteBaseScenario(db: AppDatabase, ui: UiState, persist: (db: AppDatabase) => void): string | null {
  if (!ui.open) return 'No open case';
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = viewVersion(c, ui.open);
  if (v.baseScenarioDeleted) return 'Base scenario already removed.';
  if ((v.scenarios?.length ?? 0) > 0) return 'Remove saved scenarios before deleting the Base Scenario (demo rule).';
  v.baseScenarioDeleted = true;
  v.scenarioBase = null;
  persist(db);
  return null;
}

export function requestHrPrice(
  db: AppDatabase,
  ui: UiState,
  side: 'Onshore' | 'Offshore',
  rowIndex: number,
  persist: (db: AppDatabase) => void,
  who: string,
): string | null {
  if (!ui.open || !ui.work) return 'No case';
  if (ui.dirty) return 'Save the editable draft before requesting HR pricing.';
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  const v = latest(c);
  const rows = side === 'Onshore' ? v.on : v.off;
  const r = rows[rowIndex];
  if (!r?.cat || !r.role || !r.exp) return 'Select category, role and experience first.';
  c.hrRequests = c.hrRequests ?? [];
  if (c.hrRequests.some((q) => q.rowId === r.id && q.version === v.n)) return 'Already requested';
  const prior = c.hrRequests?.length ?? 0;
  const q = {
    id: newRowId(),
    rowId: r.id,
    version: v.n,
    side,
    category: r.cat,
    role: r.role,
    experience: r.exp,
    location: r.location || c.region || '',
    status: 'Requested',
    by: who,
    ts: new Date().toISOString(),
    responses: {},
    assignedTo: prior % 2 === 0 ? 'HR SPOC 1' : 'HR SPOC 2',
  };
  c.hrRequests.push(q);
  c.hr ??= {
    assigned: ['HR SPOC 1', 'HR SPOC 2'],
    req: { role: r.role, exp: r.exp, skill: r.cat, loc: q.location },
    resp: { 'HR SPOC 1': null, 'HR SPOC 2': null },
  };
  c.ev.push({ ts: q.ts, who, type: 'HR price request', txt: `Price requested for ${r.role} / ${q.location} (Preview)`, v: 'V' + v.n });
  persist(db);
  return null;
}

export function submitHrPrice(
  db: AppDatabase,
  requestId: string,
  who: string,
  cost: number,
  price: number | null,
  note: string,
  persist: (db: AppDatabase) => void,
): string | null {
  const c = db.cases.find((x) => x.hrRequests?.some((q) => q.id === requestId));
  const q = c?.hrRequests?.find((x) => x.id === requestId);
  if (!c || !q) return 'Request not found';
  if (!(cost > 0) || !note.trim()) return 'Enter cost and assumptions';
  q.responses[who] = { cost, price, note: note.trim(), ts: new Date().toISOString() };
  q.status = 'Received';
  c.ev.push({ ts: new Date().toISOString(), who, type: 'HR price response', txt: `${who} saved pricing for ${q.role} (Preview)`, v: 'V' + q.version });
  persist(db);
  return null;
}

export function validateHrPrice(
  db: AppDatabase,
  ui: UiState,
  requestId: string,
  responseBy: string,
  persist: (db: AppDatabase) => void,
  who: string,
): string | null {
  if (!ui.open) return 'No case';
  const c = findCase(db, ui.open.id);
  const q = c?.hrRequests?.find((x) => x.id === requestId);
  if (!c || !q || !q.responses[responseBy]) return 'Response missing';
  if (!canEditCase(c, USERS.find((u) => u.id === ui.uid)!, ui.open.v) || who !== c.est) {
    return 'Only the assigned Tech COE on an editable draft can validate.';
  }
  const v = latest(c);
  if (q.version !== v.n) return 'Validate on the current draft version only.';
  const rows = q.side === 'Onshore' ? v.on : v.off;
  const r = rows.find((x) => x.id === q.rowId);
  const resp = q.responses[responseBy];
  const existing = r?.rateSnapshot || lookup(q.side, q.category, q.role, q.experience, db);
  const price = resp.price ?? existing?.price;
  if (!r || !(price != null && price > 0)) return 'A selling rate is required before validation.';
  r.rateSnapshot = {
    cost: resp.cost,
    price,
    v: {
      c1: q.side === 'Onshore' ? resp.cost : price,
      ctc: resp.cost * 2080,
      rph: q.side === 'Onshore' ? price : resp.cost,
    },
  };
  r.rateKey = [r.cat, r.role, r.exp].join('|');
  r.missingLocation = false;
  r.hrValidated = true;
  r.source = 'HR cost';
  q.status = 'Validated';
  q.validation = { by: who, responseBy, ts: new Date().toISOString() };
  c.hrStatus = 'Validated';
  v.savedSig = versionSig(v);
  v.savedRes = resOf(c, v, db);
  c.ev.push({
    ts: new Date().toISOString(),
    who,
    type: 'HR price validation',
    txt: `Validated ${responseBy} pricing for ${q.role}. (Preview Only)`,
    v: 'V' + v.n,
  });
  persist(db);
  return null;
}

export function validateHrCosts(
  db: AppDatabase,
  ui: UiState,
  persist: (db: AppDatabase) => void,
  who: string,
  selected: string,
): string | null {
  if (!ui.open) return 'No case';
  const c = findCase(db, ui.open.id);
  if (!c?.hr?.assigned.every((n) => c.hr?.resp[n])) return 'Awaiting all HR responses';
  if (who !== c.est) return 'Only the assigned Tech COE can validate.';
  if (!c.hr?.resp[selected]) return 'Response missing';
  c.hrStatus = 'Validated';
  c.hrSelected = selected;
  c.ev.push({
    ts: new Date().toISOString(),
    who,
    type: 'HR validation',
    txt: `Validated ${selected} response. Finance pricing rule required before unresolved rate lines can be calculated. (Preview Only)`,
    v: 'V' + latest(c).n,
  });
  persist(db);
  return null;
}

export function setMasterCost(db: AppDatabase, key: string, cost: number, who: string, persist: (db: AppDatabase) => void): string | null {
  if (!(cost > 0)) return 'Enter a positive hourly cost';
  db.costMaster = { ...(db.costMaster ?? {}), [key]: { cost, by: who, ts: new Date().toISOString() } };
  db.adminLog.push(`${new Date().toISOString()} — ${who} set ${key} cost to $${cost}/hr`);
  persist(db);
  return null;
}

export function assignCaseField(
  db: AppDatabase,
  caseId: string,
  key: 'est' | 'bur',
  value: string,
  persist: (db: AppDatabase) => void,
) {
  const c = findCase(db, caseId);
  if (!c) return;
  c[key] = value;
  db.adminLog.push(`${new Date().toISOString()} — Assignment ${caseId} ${key} → ${value || 'unassigned'}`);
  persist(db);
}

export function recordMockImport(db: AppDatabase, persist: (db: AppDatabase) => void, who: string) {
  const line = `${new Date().toISOString()} — Mock import recorded by ${who} (Preview Only)`;
  db.importLog.push(line);
  db.adminLog.push(line);
  persist(db);
}

export function switchCaseVersion(
  db: AppDatabase,
  ui: UiState,
  versionN: number,
  setUi: (patch: Partial<UiState>) => void,
): void {
  if (!ui.open) return;
  const c = findCase(db, ui.open.id);
  if (!c) return;
  const v = c.vs.find((x) => x.n === versionN) ?? latest(c);
  setUi({
    open: { ...ui.open, v: v.n },
    work: openCaseWork(c, v),
    dirty: false,
    noteOpen: null,
    additionalDraft: null,
  });
}

export function negotiateOffer(
  db: AppDatabase,
  ui: UiState,
  text: string,
  discount: number,
  who: string,
  setUi: (patch: Partial<UiState>) => void,
  persist: (db: AppDatabase) => void,
): string | null {
  if (!ui.open) return 'No case';
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  if (!text.trim() || discount < 0 || discount >= 100) return 'Enter an offer note and a discount from 0 to below 100%.';
  const v = latest(c);
  const n = clone(v) as (typeof c.vs)[0];
  n.n = v.n + 1;
  n.state = 'Draft';
  n.lifecycle = 'In negotiation';
  n.discount = discount;
  n.by = who;
  n.ts = new Date().toISOString();
  n.savedSig = versionSig(n);
  c.vs.push(n);
  c.route = null;
  c.quote = null;
  c.status = 'In Progress';
  c.negotiations = c.negotiations ?? [];
  c.negotiations.push({ text, discount, by: who, ts: n.ts, version: n.n });
  c.ev.push({
    who,
    ts: n.ts,
    type: 'Negotiation',
    txt: `${text} · prior approval cannot authorize this version`,
    v: 'V' + n.n,
  });
  const work = openCaseWork(c, n);
  setUi({
    open: { ...ui.open, v: n.n },
    work,
    dirty: false,
  });
  persist(db);
  return null;
}

export function submitHrLegacyResponse(
  db: AppDatabase,
  caseId: string,
  who: string,
  rate: number,
  assump: string,
  persist: () => void,
): string | null {
  const c = findCase(db, caseId);
  if (!c?.hr) return 'No HR request';
  if (!(rate > 0) || !assump.trim()) return 'Enter a cost $/hr and assumptions';
  c.hr.resp[who] = { rate, assump, ts: new Date().toISOString() };
  c.ev.push({
    ts: new Date().toISOString(),
    who,
    type: 'HR response',
    txt: `${who} submitted a private response (Preview)`,
  });
  persist();
  return null;
}