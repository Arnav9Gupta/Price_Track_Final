import type { AppDataMode } from '../context/AppDataContext';
import type { DemoUser } from '../domain/types';

/** Vaibhav workflow demo identities — no standalone reviewer/HR comment sections in Live. */
export const LIVE_STANDALONE_COMMENTS_EXCLUDED_USER_IDS = new Set([
  'saleslead',
  'priya',
  'neha',
  'evpfinance',
  'ceo',
  'hr1',
  'hr2',
]);

export function isLiveStandaloneCommentsExcludedUser(user: DemoUser): boolean {
  return LIVE_STANDALONE_COMMENTS_EXCLUDED_USER_IDS.has(user.id);
}

/**
 * Live opportunity workspaces for the seven demo identities must not render
 * standalone Reviewer Comments / HR Comments sections (modals only).
 */
export function shouldSuppressStandaloneReviewerComments(user: DemoUser, mode: AppDataMode): boolean {
  return mode === 'live' && isLiveStandaloneCommentsExcludedUser(user);
}

export function isLiveApprovalFooterIdentity(user: DemoUser, mode: AppDataMode): boolean {
  if (mode !== 'live' || !isLiveStandaloneCommentsExcludedUser(user)) return false;
  return user.cls === 'rev' || user.id === 'priya';
}