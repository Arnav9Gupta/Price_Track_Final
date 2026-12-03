import { APPROVAL_STATUS, valueRoleLabel } from '../domain/valueApproval';
import { AWAIT } from '../domain/constants';
import type { ApprovalRoute, PricingCase, Version } from '../domain/types';
import type { ApiPricingVersion } from './apiTypes';

type ApprovalStepRow = {
  step_id?: string;
  reviewer_role_key?: string;
  reviewer_user_id?: string | null;
  reviewer_display_name?: string | null;
  sequence_number?: number;
  status?: string;
};

type ApprovalDecisionRow = {
  step_id?: string;
  decision?: string;
  comments?: string | null;
  decided_at?: string | null;
};

type ApprovalDetail = {
  request?: {
    approval_request_id?: string;
    version_id?: string;
    status?: string;
    route_snapshot?: string;
  };
  steps?: ApprovalStepRow[];
  decisions?: ApprovalDecisionRow[];
};

const ROLE_MAP: Record<string, string> = {
  bu_head: 'BU',
  BU: 'BU',
  sales_lead: 'SalesLead',
  sales: 'SalesLead',
  SalesLead: 'SalesLead',
  evp: 'EVP',
  EVP: 'EVP',
};

function mapUiRole(roleKey: string): string {
  const norm = roleKey.trim();
  return ROLE_MAP[norm] ?? ROLE_MAP[norm.toLowerCase()] ?? norm;
}

function workflowCaseStatus(detail: ApprovalDetail | null | undefined): string | null {
  const req = detail?.request;
  if (!req?.status) return null;
  if (req.status === 'Approved') return 'Approved';
  if (req.status === 'ChangesRequested') return 'Rework Required';
  if (req.status !== 'Pending') return req.status;
  const active = (detail?.steps ?? []).find((s) => s.status === 'Pending');
  if (!active?.reviewer_role_key) return 'Submitted';
  const uiRole = mapUiRole(active.reviewer_role_key);
  return APPROVAL_STATUS[uiRole] ?? 'Submitted';
}

export function buildApprovalRouteFromDetail(
  detail: ApprovalDetail | null | undefined,
  versionNumber: number,
  reviewerNames?: Record<string, string>,
): ApprovalRoute | null {
  if (!detail?.request) return null;
  let snap = detail.request.route_snapshot ?? '';
  try {
    if (snap.startsWith('{')) {
      const parsed = JSON.parse(snap) as { revenue?: string; gm?: string };
      snap = `Opportunity ${parsed.revenue ?? '—'} · GM ${parsed.gm ?? '—'}`;
    }
  } catch {
    /* keep raw snapshot */
  }
  const decisionsByStep = new Map(
    (detail.decisions ?? []).map((d) => [d.step_id, d] as const),
  );
  const steps = [...(detail.steps ?? [])]
    .sort((a, b) => (a.sequence_number ?? 0) - (b.sequence_number ?? 0))
    .map((s) => {
      const uiRole = mapUiRole(s.reviewer_role_key ?? '');
      const who =
        s.reviewer_display_name?.trim() ||
        (s.reviewer_user_id && reviewerNames?.[s.reviewer_user_id]) ||
        (s.reviewer_user_id ? 'Assigned reviewer' : valueRoleLabel(uiRole));
      const decRow = s.step_id ? decisionsByStep.get(s.step_id) : undefined;
      const dec =
        decRow && decRow.decision
          ? {
              d: decRow.decision === 'Request Changes' ? 'Returned' : decRow.decision,
              reason: (decRow.comments ?? '').trim() || '—',
              ts: decRow.decided_at ?? new Date().toISOString(),
            }
          : null;
      return { role: uiRole, who, dec };
    });
  let amount: number | null = null;
  let gm: number | null = null;
  try {
    if (detail.request.route_snapshot?.startsWith('{')) {
      const parsed = JSON.parse(detail.request.route_snapshot) as { revenue?: string; gm?: string };
      amount = parsed.revenue != null ? Number(parsed.revenue) : null;
      gm = parsed.gm != null ? Number(parsed.gm) : null;
    }
  } catch {
    amount = null;
    gm = null;
  }
  return {
    pol: 'Governance 9003',
    snap,
    steps,
    ver: versionNumber,
    policyKind: 'value_gm',
    amount: Number.isFinite(amount) ? amount : null,
    gm: Number.isFinite(gm) ? gm : null,
  };
}

export function applyLiveApprovalState(
  pricingCase: PricingCase,
  versions: ApiPricingVersion[],
  detail: ApprovalDetail | null | undefined,
): PricingCase {
  const status = workflowCaseStatus(detail);
  const versionId = detail?.request?.version_id;
  const versionStub = versionId
    ? versions.find((v) => v.version_id === versionId)
  : null;
  const versionNumber = versionStub?.version_number ?? pricingCase.vs[pricingCase.vs.length - 1]?.n ?? 1;
  const route = buildApprovalRouteFromDetail(detail, versionNumber);
  const nextStatus = status && AWAIT.includes(status) ? status : status ?? pricingCase.status;
  const vs = pricingCase.vs.map((v) => {
    if (v.n !== versionNumber) return v;
    const state =
      detail?.request?.status === 'Approved'
        ? 'Approved'
        : detail?.request?.status === 'ChangesRequested'
          ? 'Returned'
          : v.state;
    return { ...v, state, approvalSnapshot: route };
  });
  return {
    ...pricingCase,
    status: nextStatus ?? pricingCase.status,
    route,
    vs,
  };
}

export function pendingRequestId(
  detail: (ApprovalDetail & { actionable?: boolean }) | null | undefined,
): string | null {
  const id = detail?.request?.approval_request_id;
  if (!id) return null;
  if (detail?.actionable === false) return null;
  if (detail?.request?.status && detail.request.status !== 'Pending') return null;
  return String(id);
}

export function liveMyApprovalStep(
  detail: ApprovalDetail | null | undefined,
  sessionUserId: string | null | undefined,
) {
  if (!sessionUserId || !detail?.steps) return null;
  const active = detail.steps.find((s) => s.status === 'Pending');
  if (!active) return null;
  if (String(active.reviewer_user_id ?? '').toLowerCase() !== sessionUserId.toLowerCase()) {
    return null;
  }
  const uiRole = mapUiRole(active.reviewer_role_key ?? '');
  return { role: uiRole, stepId: active.step_id, sequence: active.sequence_number };
}

export function versionForOpenApproval(
  pricingCase: PricingCase,
  detail: ApprovalDetail | null | undefined,
): Version {
  const ver = detail?.request?.version_id;
  if (!ver) return pricingCase.vs[pricingCase.vs.length - 1];
  const n = pricingCase.vs.find((v) => v.approvalSnapshot)?.n;
  return pricingCase.vs.find((x) => x.n === n) ?? pricingCase.vs[pricingCase.vs.length - 1];
}