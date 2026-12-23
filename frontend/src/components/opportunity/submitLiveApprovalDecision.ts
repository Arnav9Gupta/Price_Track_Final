import { postApprovalDecision } from '../../services/liveApiAdapter';
import type { PricingCase } from '../../domain/types';
import type { LiveCaseBundle } from '../../context/AppDataContext';
import type { VersionApprovalDetail } from '../../live/liveApprovalByVersion';
import { liveMyApprovalStep, livePricingApprovalActContext, pendingRequestId } from '../../live/liveApprovalRoute';

export async function submitLiveApprovalDecision(
  pricingCase: PricingCase,
  liveCaseBundle: LiveCaseBundle | null | undefined,
  sessionUserId: string | null | undefined,
  decision: 'Approved' | 'Returned' | 'Rejected',
  reason: string,
): Promise<void> {
  const ctx = livePricingApprovalActContext(
    pricingCase,
    (liveCaseBundle?.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null> | null) ?? null,
    sessionUserId,
  );
  const detail = ctx.detail as Parameters<typeof liveMyApprovalStep>[0];
  const requestId = pendingRequestId(detail) ?? ctx.requestId;
  const step = liveMyApprovalStep(detail, sessionUserId);
  if (!requestId || !step) {
    throw new Error('No active approval action is assigned to you for this opportunity');
  }
  if (decision === 'Returned' && !reason.trim()) {
    throw new Error('A reason is required to return for rework');
  }
  if (decision === 'Rejected' && !reason.trim()) {
    throw new Error('A reason is required to reject this proposal');
  }
  const kind =
    decision === 'Approved' ? 'approve' : decision === 'Rejected' ? 'reject' : 'request-changes';
  await postApprovalDecision(pricingCase.id, requestId, kind, reason);
}