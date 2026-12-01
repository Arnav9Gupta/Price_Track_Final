import type { OdcRow } from '../domain/types';

/** Live Mode Additional Costs roster (PT5B_1–PT5B_4); Preview keeps domain/constants ODC_ITEMS. */
export const LIVE_ODC_ITEMS = [
  'Leadership Oversight Costs',
  'Cost Allocations',
  'Organization-Wide Costs',
  'Billing and Invoicing Cost',
] as const;

const LIVE_ODC_NOTES: Record<string, string> = {
  'Leadership Oversight Costs': 'Leadership hours/month',
  'Cost Allocations': 'Recruitment support',
  'Organization-Wide Costs': 'Shared organizational expenses',
  'Billing and Invoicing Cost': 'Invoices/month',
};

export function liveOdcDefaults(): OdcRow[] {
  return LIVE_ODC_ITEMS.map((item) => ({
    item,
    quantity: '',
    unitCost: '',
    months: '',
    notes: LIVE_ODC_NOTES[item] ?? '',
  }));
}