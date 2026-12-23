/** Live Mode resource estimation dropdown contract (Onshore + Offshore). Preview uses domain/constants.ts. */

import { CATS } from '../domain/constants';

export const LIVE_RESOURCE_CATEGORIES = [
  'Analytics',
  'Data Engineering',
  'BI',
  'AIML',
] as const;

export const LIVE_RESOURCE_ROLES = ['Analyst', 'Senior Analyst', 'Lead Analyst'] as const;

export const LIVE_RESOURCE_EXPERIENCE = ['0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs'] as const;

export const LIVE_UNUSED_COVERED_OPTIONS = ['Yes', 'No'] as const;

export const LIVE_RESOURCE_COLUMN_LABELS: Record<string, string> = {
  cat: 'Category',
  role: 'Role',
  exp: 'Experience',
  bill: 'Utilization (%)',
  hoursUsed: 'Total Hours Used',
  unused: 'Unused Capacity (%)',
  unusedHrs: 'Unused Hours',
  covered: 'Unused Capacity covered in the project',
  c1: 'Cost ($/hr)',
  ctc: 'Annual CTC ($)',
  rph: 'Price ($/hr)',
  tc: 'Total Cost (USD)',
  tr: 'Total Revenue (USD)',
  notes: 'Notes',
};

/** Preview: roles per category. Live: same three role_ref values for every category. */
export function liveRolesForCategory(category: string, liveDropdowns: boolean): string[] {
  if (!liveDropdowns) {
    return category.trim() ? [...(CATS[category] ?? [])] : [];
  }
  return [...LIVE_RESOURCE_ROLES];
}

export const LIVE_RESOURCE_PLACEHOLDERS = {
  cat: 'Select Category',
  role: 'Select Role',
  exp: 'Select Experience',
  covered: 'Select',
} as const;

/** Normalize experience labels from SQL (en-dash legacy) for display and save. */
export function normalizeLiveExperience(value: string | null | undefined): string {
  return (value ?? '').trim().replace(/\u2013/g, '-');
}

export function isLiveCategory(value: string): boolean {
  return (LIVE_RESOURCE_CATEGORIES as readonly string[]).includes(value);
}

export function isLiveRole(value: string): boolean {
  return (LIVE_RESOURCE_ROLES as readonly string[]).includes(value);
}

export function isLiveExperience(value: string): boolean {
  const n = normalizeLiveExperience(value);
  return (LIVE_RESOURCE_EXPERIENCE as readonly string[]).includes(n);
}

export function isLiveUnusedCovered(value: string): boolean {
  return (LIVE_UNUSED_COVERED_OPTIONS as readonly string[]).includes(value);
}
