import { buildApprovalRouteFromDetail } from './liveApprovalRoute';
import type { ApprovalRoute, PricingCase } from '../domain/types';
import type { ApiPricingVersion } from './apiTypes';

export type VersionApprovalDetail = {
  version_number?: number;
  approval_request_id?: string | null;
  actionable?: boolean;
  request?: {
    approval_request_id?: string;
    version_id?: string;
    status?: string;
    route_snapshot?: string;
  };
  steps?: unknown[];
  decisions?: unknown[];
};

export function versionIdForNumber(versions: ApiPricingVersion[], versionNumber: number): string | null {
  const row = versions.find((v) => Number(v.version_number) === versionNumber);
  return row?.version_id ? String(row.version_id) : null;
}

export function approvalRequestIdForVersion(
  history: { version_id?: string; approval_request_id?: string; status?: string }[],
  versionId: string | null,
): string | null {
  if (!versionId) return null;
  const rows = history.filter((h) => String(h.version_id).toLowerCase() === versionId.toLowerCase());
  if (!rows.length) return null;
  const pick = [...rows].reverse()[0];
  return pick?.approval_request_id ? String(pick.approval_request_id) : null;
}

export function routeForVersionDetail(
  detail: VersionApprovalDetail | null | undefined,
  versionNumber: number,
): ApprovalRoute | null {
  if (!detail?.request) return null;
  return buildApprovalRouteFromDetail(
    detail as Parameters<typeof buildApprovalRouteFromDetail>[0],
    versionNumber,
  );
}

export function applyVersionApprovalView(
  pricingCase: PricingCase,
  versionNumber: number,
  detail: VersionApprovalDetail | null | undefined,
): PricingCase {
  const route = routeForVersionDetail(detail, versionNumber);
  const vs = pricingCase.vs.map((v) => (v.n === versionNumber ? { ...v, approvalSnapshot: route } : v));
  return {
    ...pricingCase,
    vs,
    route: versionNumber === pricingCase.vs[pricingCase.vs.length - 1]?.n ? route : pricingCase.route,
  };
}

export function isDraftWithoutCapture(versionNumber: number, versions: ApiPricingVersion[]): boolean {
  const captured = versions.some((v) => Number(v.version_number) === versionNumber);
  return !captured;
}