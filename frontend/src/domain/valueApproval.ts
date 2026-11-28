import { VALUE_POLICY } from './constants';
import { money, pc } from './format';
import type { PricingCase, Version } from './types';

export const VALUE_POLICY_META = {
  basis: 'Salesforce opportunity amount (USD)',
  small: 250_000,
  large: 1_000_000,
  gmBoundary: 0.5,
  ...VALUE_POLICY,
};

export const APPROVAL_STATUS: Record<string, string> = {
  BU: 'Submitted for BU Approval',
  Finance: 'Escalated to Finance — outside this demo',
  Executive: 'Escalated to CEO — outside this demo',
  SalesLead: 'Awaiting Sales Lead Approval',
  EVP: 'Awaiting EVP Approval',
};

const VALUE_ROLE_LABELS: Record<string, string> = {
  BU: 'BU Head',
  SalesLead: 'Sales Lead',
  EVP: 'EVP',
  Finance: 'Finance',
  Executive: 'Executive',
};

export function valueApprovalPlan(c: PricingCase, v: Version) {
  const amount = Number(c.src);
  const gm = v.gm;
  if (!Number.isFinite(amount) || amount < 0) return { roles: [] as string[], text: 'Opportunity amount required' };
  if (amount < VALUE_POLICY_META.small) return { roles: ['SalesLead'], text: 'Sales Lead approval needed' };
  if (amount > VALUE_POLICY_META.large) return { roles: ['BU', 'SalesLead', 'EVP'], text: 'BU Head, Sales Lead and EVP approvals needed' };
  if (gm == null || !Number.isFinite(gm)) return { roles: [] as string[], text: 'Actual GM required to determine approvals' };
  return gm >= VALUE_POLICY_META.gmBoundary
    ? { roles: ['BU', 'SalesLead'], text: 'BU Head and Sales Lead approvals needed' }
    : { roles: ['BU', 'SalesLead', 'EVP'], text: 'BU Head, Sales Lead and EVP reviews needed' };
}

export function valueApprovalSteps(c: PricingCase, v: Version) {
  return valueApprovalPlan(c, v).roles.map((role) => ({
    role,
    who: role === 'BU' ? c.bur : role === 'EVP' ? 'EVP' : VALUE_ROLE_LABELS[role] || role,
    dec: null as null | { d: string; reason: string; ts: string },
  }));
}

export function submitPreviewHtml(c: PricingCase, v: Version) {
  const plan = valueApprovalPlan(c, v);
  return `Opportunity amount: ${money(c.src)}<br/>GM: ${v.gm == null ? 'Unavailable' : pc(v.gm)} (${v.gmSource || 'Synthetic GM reference (not calculated)'})<br/>${plan.text}`;
}

export function tierForCm(cm: number | null, policy: { cm: number; finance?: number; ceo?: number }) {
  if (cm == null) return 'Exception';
  if (cm > policy.cm) return 'BU';
  if (cm >= (policy.finance ?? 0.35)) return 'Finance';
  if (cm >= (policy.ceo ?? 0.25)) return 'CEO';
  return 'Exception';
}

export function valueRoleLabel(role: string) {
  return VALUE_ROLE_LABELS[role] || role;
}