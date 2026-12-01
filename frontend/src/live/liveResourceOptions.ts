/** Live Mode resource estimation dropdown contract (Onshore + Offshore). Preview uses domain/constants.ts. */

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
  covered: 'Unused Capability covered in the project',
};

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

/** Include persisted legacy SQL values in dropdowns until the user picks a roster option. */
export function selectOptionsWithLegacy(roster: readonly string[], current: string | null | undefined): string[] {
  const value = (current ?? '').trim();
  if (!value) return [...roster];
  if ((roster as readonly string[]).includes(value)) return [...roster];
  return [value, ...roster];
}