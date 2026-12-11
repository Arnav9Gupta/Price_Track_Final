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

/** Manage Pricing Financial Summary collapse (Tech COE, Client Partner, Admin only). */
const FINANCIAL_SUMMARY_COLLAPSE_USER_IDS = new Set(['aarav', 'priya', 'asha']);

export function canCollapseFinancialSummary(user: DemoUser): boolean {
  return FINANCIAL_SUMMARY_COLLAPSE_USER_IDS.has(user.id);
}

/** Collapsed Case Summary shows this many leading fields (first row on desktop). */
export const CASE_SUMMARY_COLLAPSED_FIELD_COUNT = 4;