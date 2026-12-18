import { AWAIT } from './constants';
import type { AppDatabase, DemoUser, PricingCase, Version } from './types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import { isWorkingDraftDisplayState } from '../live/liveVersionLifecycle';

export function latest(c: PricingCase): Version {
  return c.vs[c.vs.length - 1];
}

export function activeStep(c: PricingCase) {
  if (!AWAIT.includes(c.status) || !c.route) return null;
  return c.route.steps.find((s) => !s.dec) ?? null;
}

export function myStep(c: PricingCase, user: DemoUser) {
  const s = activeStep(c);
  if (!s) return null;
  if (s.who === user.name) return s;
  if (s.role === 'SalesLead' && user.id === 'saleslead') return s;
  if (s.role === 'EVP' && user.id === 'evpfinance') return s;
  if (s.role === 'Executive' && user.name.includes('CEO')) return s;
  if (s.role === 'Finance' && user.name.includes('Finance')) return s;
  return null;
}

export function canViewClientCard(uid: string) {
  return uid === 'asha' || uid === 'evpfinance';
}

export function canEditMasterCost(uid: string) {
  return uid === 'asha' || uid === 'evpfinance';
}

export function activeWorkingVersionNumber(
  c: PricingCase,
  bundle?: LiveCaseBundle | null,
): number {
  const status = (bundle?.draftStatus ?? '').trim();
  const logical =
    bundle?.logicalWorkingVersionNumber ?? bundle?.activeWorkingVersionNumber ?? null;
  if (status === 'Editable' && typeof logical === 'number' && Number.isFinite(logical)) {
    if (c.vs.some((v) => v.n === logical)) return logical;
  }
  const tail = latest(c);
  if (tail.state === 'Draft' || tail.state === 'Working Draft') return tail.n;
  return tail.n;
}

export function canEditLiveWorkingDraft(
  c: PricingCase,
  openVersion: number | null,
  bundle?: LiveCaseBundle | null,
): boolean {
  const workingN = activeWorkingVersionNumber(c, bundle);
  const working = c.vs.find((x) => x.n === workingN) ?? latest(c);
  const v = openVersion != null ? c.vs.find((x) => x.n === openVersion) ?? working : working;
  return v.n === workingN && isWorkingDraftDisplayState(working.state);
}

/** Simulation staging edits the logical working draft, not the historical version selector row. */
export function canEditSimulationStaging(
  c: PricingCase,
  user: DemoUser,
  bundle: LiveCaseBundle | null | undefined,
): boolean {
  if (user.cls === 'hr') return false;
  if (!bundle?.draftStatus || bundle.draftStatus !== 'Editable') return false;
  const workingN = activeWorkingVersionNumber(c, bundle);
  const working = c.vs.find((x) => x.n === workingN) ?? latest(c);
  if (working.n !== workingN || !isWorkingDraftDisplayState(working.state)) return false;
  if (bundle.resourcesWritable === true) return true;
  if (bundle.effectiveRatesWritable === true) return true;
  return false;
}

function liveBundleAfterReopen(bundle: LiveCaseBundle): LiveCaseBundle {
  return { ...bundle, draftStatus: 'Editable' };
}

export function canSaveLiveWorkspace(
  c: PricingCase,
  user: DemoUser,
  openVersion: number | null,
  db: AppDatabase,
  bundle: LiveCaseBundle | null | undefined,
): boolean {
  if (!bundle?.draftStatus) return false;
  if (bundle.draftStatus === 'Editable') {
    return (
      canEditLiveResources(c, openVersion, bundle) ||
      canEditLiveRateFields(c, user, openVersion, 'live', bundle)
    );
  }
  if (bundle.draftStatus === 'Locked' && bundle.reopenPermitted) {
    const after = liveBundleAfterReopen(bundle);
    return (
      canEditLiveResources(c, openVersion, after) ||
      canEditLiveRateFields(c, user, openVersion, 'live', after)
    );
  }
  return false;
}

export function canEditLiveResources(
  c: PricingCase,
  openVersion: number | null,
  bundle: LiveCaseBundle | null | undefined,
): boolean {
  if (!canEditLiveWorkingDraft(c, openVersion, bundle)) return false;
  if (bundle?.resourcesWritable !== true) return false;
  if (bundle.draftStatus && bundle.draftStatus !== 'Editable') return false;
  return true;
}

export function liveEditBlockReason(
  c: PricingCase,
  openVersion: number | null,
  bundle: LiveCaseBundle | null | undefined,
): string {
  if (!canEditLiveWorkingDraft(c, openVersion, bundle)) return 'Viewing a historical version or non-working draft';
  if (bundle?.draftStatus && bundle.draftStatus !== 'Editable') {
    return `Working Draft is ${bundle.draftStatus} (server)`;
  }
  if (bundle?.resourcesWritable === false) {
    return 'Server denied resource writes — assign Tech COE or use a user with pricing:case:write';
  }
  if (bundle?.resourcesWritable == null) {
    return 'Resource write capability not loaded — check GET /draft/revision (draft_status, resources_writable)';
  }
  return 'Read-only for your identity';
}

export function canEditLiveAdditionalCosts(
  c: PricingCase,
  user: DemoUser,
  openVersion: number | null,
  db: AppDatabase,
  mode: 'preview' | 'live',
  liveBundle?: LiveCaseBundle | null,
): boolean {
  if (user.cls === 'hr') return false;
  if (mode === 'live') {
    if (!canEditLiveWorkingDraft(c, openVersion, liveBundle)) return false;
    if (liveBundle?.draftStatus && liveBundle.draftStatus !== 'Editable') return false;
    if (liveBundle?.resourcesWritable !== true) return false;
    return costOk(user, db, mode);
  }
  return canEditCase(c, user, openVersion, mode, liveBundle);
}

export function liveAdditionalCostsBlockReason(
  c: PricingCase,
  user: DemoUser,
  openVersion: number | null,
  db: AppDatabase,
  liveBundle?: LiveCaseBundle | null,
): string {
  if (!canEditLiveWorkingDraft(c, openVersion, liveBundle)) return 'Viewing a historical version or non-working draft';
  if (liveBundle?.draftStatus && liveBundle.draftStatus !== 'Editable') {
    return `Working Draft is ${liveBundle.draftStatus} (server)`;
  }
  if (!costOk(user, db, 'live')) return 'Financial permission required to edit and save Additional Costs';
  if (liveBundle?.resourcesWritable !== true) {
    return liveEditBlockReason(c, openVersion, liveBundle);
  }
  return '';
}

export function canEditCase(
  c: PricingCase,
  user: DemoUser,
  openVersion: number | null,
  mode: 'preview' | 'live' = 'preview',
  liveBundle?: LiveCaseBundle | null,
): boolean {
  if (mode === 'live') {
    return user.cls !== 'hr' && canEditLiveResources(c, openVersion, liveBundle);
  }
  const v = openVersion != null ? c.vs.find((x) => x.n === openVersion) ?? latest(c) : latest(c);
  return (
    user.cls === 'est' &&
    c.est === user.name &&
    v.n === latest(c).n &&
    latest(c).state === 'Draft' &&
    ['Requested', 'In Progress', 'Rework Required', 'Revision Requested'].includes(c.status)
  );
}

export function demoRateEditable(
  c: PricingCase,
  openVersion: number | null,
  mode: 'preview' | 'live' = 'preview',
): boolean {
  const v = openVersion != null ? c.vs.find((x) => x.n === openVersion) ?? latest(c) : latest(c);
  const working = latest(c);
  const draftish = mode === 'live' ? working.state === 'Working Draft' || working.state === 'Draft' : working.state === 'Draft';
  if (mode === 'live') {
    return v.n === working.n && draftish;
  }
  return (
    v.n === working.n &&
    draftish &&
    ['Requested', 'In Progress', 'Rework Required', 'Revision Requested'].includes(c.status)
  );
}

/** Live Cost/Price $/hr — editable working draft with resource write or dev effective-rate policy. */
export function canEditLiveRateFields(
  c: PricingCase,
  user: DemoUser,
  openVersion: number | null,
  mode: 'preview' | 'live',
  liveBundle?: LiveCaseBundle | null,
): boolean {
  if (mode !== 'live') return demoRateEditable(c, openVersion, mode);
  if (!canEditLiveWorkingDraft(c, openVersion, liveBundle)) return false;
  if (liveBundle?.draftStatus && liveBundle.draftStatus !== 'Editable') return false;
  if (liveBundle?.resourcesWritable === true) return true;
  if (liveBundle?.effectiveRatesWritable === true) return true;
  return false;
}

export function costOk(user: DemoUser, db: AppDatabase, mode: 'preview' | 'live' = 'preview'): boolean {
  const granted = !!db.costPerm[user.id];
  if (mode === 'live') return granted;
  if (user.cls === 'hr') return false;
  return granted;
}

export function revOk(user: DemoUser, db?: AppDatabase, mode: 'preview' | 'live' = 'preview'): boolean {
  if (mode === 'live' && db && db.costPerm[user.id]) return true;
  return user.cls !== 'hr';
}

export function adminAreas(uid: string): string[] {
  return (
    {
      asha: ['Users & Access', 'Assignments', 'Pricing Master', 'Approval Policy', 'Data Import', 'System Status', 'Audit'],
      audit: ['Audit'],
      evpfinance: ['Pricing Master'],
      cfo: ['Approval Policy'],
    } as Record<string, string[]>
  )[uid] || [];
}

export function adminEdit(uid: string): boolean {
  return uid === 'asha';
}

export function stCls(s: string): string {
  if (s === 'Approved') return 'ok';
  if (s === 'Rework Required' || s === 'Revision Requested') return 'er';
  if (AWAIT.includes(s)) return 'pu';
  if (s === 'Requested') return 'mu';
  return 'wa';
}