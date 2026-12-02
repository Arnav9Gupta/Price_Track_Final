import { ODC_ITEMS } from './constants';
import type { OdcRow } from './types';

const ADDITIONAL_NOTES: Record<string, string> = {
  'Leadership Oversight': 'Leadership hours/month',
  'Cost Allocations': 'Recruitment support',
  'Organization-Wide Costs': 'Shared organizational expenses',
  'Billing & Invoicing Costs': 'Invoices/month',
  Travel: 'Client visits',
  'Software/Tools': 'C5i Foresight product usage',
  'Product/IP/Setup': 'One-time setup',
};

export function additionalNote(row: Pick<OdcRow, 'item'>): string {
  const item =
    (
      {
        'Organization Wide Costs': 'Organization-Wide Costs',
        'Billing and Invoicing Cost': 'Billing & Invoicing Costs',
      } as Record<string, string>
    )[row.item] || row.item;
  return ADDITIONAL_NOTES[item] || '';
}

export function odcDefaults(): OdcRow[] {
  return ODC_ITEMS.map((item) => ({
    item,
    quantity: '',
    unitCost: '',
    months: '',
    notes: additionalNote({ item }),
  }));
}

export function odcNumber(value: unknown): number | null {
  if (value === '' || value == null || (typeof value === 'string' && !value.trim())) return null;
  const n = Number(value);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function rHasInput(value: unknown): boolean {
  return value !== '' && value != null && value !== undefined && String(value).trim() !== '';
}

export function odcLine(row: OdcRow): number | null {
  const values = ['quantity', 'unitCost', 'months'].map((k) => odcNumber(row[k as keyof OdcRow]));
  if (!values.every((x) => x !== null)) return null;
  return values.reduce<number>((a, b) => a * (b as number), 1);
}

export function odcResult(rows: OdcRow[], legacy = false) {
  const amounts = rows.map((r) => odcLine(r));
  const missing = amounts.reduce<number[]>((a, n, i) => {
    if (
      n === null &&
      (['quantity', 'unitCost', 'months'] as const).some((k) => rHasInput(rows[i][k]))
    ) {
      a.push(i);
    }
    return a;
  }, []);
  return {
    cost: legacy
      ? 0
      : missing.length
        ? null
        : amounts.filter((n): n is number => n !== null).reduce((sum, n) => sum + n, 0),
    missing,
    legacy,
    amounts,
  };
}

export function fixedAdditionalNotes(rows: OdcRow[]): OdcRow[] {
  for (const row of rows) row.notes = additionalNote(row);
  return rows;
}

const ADDITIONAL_FIELDS = ['quantity', 'unitCost', 'months'] as const;

function normalizeAdditionalField(value: unknown): string {
  if (value === '' || value == null) return '';
  const n = Number(value);
  return Number.isFinite(n) ? String(n) : String(value).trim();
}

function normalizeAdditionalRows(rows: OdcRow[]): string {
  return rows
    .map((r) => ADDITIONAL_FIELDS.map((k) => normalizeAdditionalField(r[k])).join('\t'))
    .join('\n');
}

/** True when staged Additional Costs differ from last committed work copy (Live + Preview). */
export function additionalCostsPending(committed: OdcRow[], staged: OdcRow[]): boolean {
  if (committed.length !== staged.length) return true;
  return normalizeAdditionalRows(committed) !== normalizeAdditionalRows(staged);
}