import type { PricingCase } from '../../domain/types';
import type { AppDataMode, LiveCaseBundle } from '../../context/AppDataContext';
import type { DemoUser } from '../../domain/types';
import { livePricingApprovalActContext } from '../../live/liveApprovalRoute';
import { opportunityViewForUser, type OpportunityViewKind } from '../../live/roleOpportunityView';

/** Dedicated full-page opportunity surfaces (Live reviewers + HR; Live CP when assigned approver). */
export function resolveDedicatedOpportunityView(
  user: DemoUser,
  mode: AppDataMode,
  pricingCase: PricingCase,
  liveCaseBundle: LiveCaseBundle | null | undefined,
  sessionUserId: string | null | undefined,
): OpportunityViewKind | null {
  const base = opportunityViewForUser(user);
  if (base === 'employee_cost_request' || base === 'pricing_approval_review') {
    return base;
  }
  if (mode === 'live' && user.cls === 'cp') {
    const { canAct } = livePricingApprovalActContext(
      pricingCase,
      (liveCaseBundle?.approvalDetailsByVersion as Record<number, unknown> | null) ?? null,
      sessionUserId,
    );
    if (canAct) return 'pricing_approval_review';
  }
  return null;
}

export function usesDedicatedOpportunitySurface(
  user: DemoUser,
  mode: AppDataMode,
  pricingCase: PricingCase,
  liveCaseBundle: LiveCaseBundle | null | undefined,
  sessionUserId: string | null | undefined,
): boolean {
  return resolveDedicatedOpportunityView(user, mode, pricingCase, liveCaseBundle, sessionUserId) != null;
}