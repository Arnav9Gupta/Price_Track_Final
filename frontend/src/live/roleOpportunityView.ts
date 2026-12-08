import type { DemoUser } from '../domain/types';

/** Role-specific opportunity detail surface (dashboard stays shared). */
export type OpportunityViewKind =
  | 'pricing_workspace'
  | 'client_partner'
  | 'admin'
  | 'pricing_approval_review'
  | 'employee_cost_request';

export function opportunityViewForUser(user: DemoUser): OpportunityViewKind {
  if (user.cls === 'hr') return 'employee_cost_request';
  if (user.cls === 'rev') return 'pricing_approval_review';
  if (user.id === 'asha') return 'admin';
  if (user.cls === 'cp') return 'client_partner';
  return 'pricing_workspace';
}

export function usesDedicatedOpportunityPage(kind: OpportunityViewKind): boolean {
  return kind === 'employee_cost_request' || kind === 'pricing_approval_review';
}

export function isApprovalReviewerUser(user: DemoUser): boolean {
  return user.cls === 'rev';
}

export function isHrSpocUser(user: DemoUser): boolean {
  return user.cls === 'hr';
}