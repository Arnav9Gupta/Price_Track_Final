import type { PricingCase } from './types';
import type { AppDataMode } from '../context/AppDataContext';

const UNAVAIL = '—';

/** Internal UUID for API routes; user-visible case reference in Live Mode. */
export function casePrimaryKey(c: Pick<PricingCase, 'id'>): string {
  return c.id;
}

export function caseUserLabel(c: Pick<PricingCase, 'id' | 'displayId'>, mode?: AppDataMode): string {
  if (mode !== 'live') return c.id;
  const label = (c.displayId ?? '').trim();
  return label || UNAVAIL;
}