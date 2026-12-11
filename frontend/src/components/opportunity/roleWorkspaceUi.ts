import type { DemoUser } from '../../domain/types';

/** BU Head, EVP, CEO, Sales Lead, HR SPOC 1/2 — reviewer workspace chrome (no section icons, compact tables). */
const REVIEWER_WORKSPACE_USER_IDS = new Set([
  'neha',
  'evpfinance',
  'ceo',
  'saleslead',
  'hr1',
  'hr2',
]);

export function usesReviewerWorkspaceChrome(user: DemoUser): boolean {
  return REVIEWER_WORKSPACE_USER_IDS.has(user.id);
}