import { HPM } from './constants';
import type { ResourceRow } from './types';

export type UtilizationEditField = 'bill' | 'hoursUsed' | 'unused' | 'unusedHrs';

export type UtilizationMetrics = {
  available: number | null;
  utilizationPct: number | null;
  hoursUsed: number | null;
  unusedPct: number | null;
  unusedHours: number | null;
};

export function resolveHoursPerMonth(value?: number | string | null): number {
  const n = Number(value);
  return Number.isFinite(n) && n > 0 ? n : HPM;
}

export function parseEffortQuantity(v: string | number | null | undefined): number | null {
  if (v === '' || v == null) return null;
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function totalAvailableHours(
  ppl: string | number,
  mo: string | number,
  hoursPerMonth: number,
): number | null {
  const people = parseEffortQuantity(ppl);
  const months = parseEffortQuantity(mo);
  if (people == null || months == null || people <= 0 || months <= 0 || hoursPerMonth <= 0) return null;
  return people * months * hoursPerMonth;
}

export function parseUtilizationPercent(bill: string | number | null | undefined): number | null {
  if (bill === '' || bill == null) return null;
  const n = Number(bill);
  if (!Number.isFinite(n) || n < 0 || n > 100) return null;
  return n;
}

export function clampUtilizationPercent(n: number): number {
  if (!Number.isFinite(n)) return 0;
  return Math.min(100, Math.max(0, n));
}

/** Authoritative bill (%) drives derived hour fields — do not persist hours separately. */
export function deriveUtilizationMetrics(
  row: Pick<ResourceRow, 'ppl' | 'mo' | 'bill'>,
  hoursPerMonth: number | null,
): UtilizationMetrics {
  if (hoursPerMonth == null || !Number.isFinite(hoursPerMonth) || hoursPerMonth <= 0) {
    const utilizationPct = parseUtilizationPercent(row.bill);
    return {
      available: null,
      utilizationPct,
      hoursUsed: null,
      unusedPct: utilizationPct != null ? 100 - utilizationPct : null,
      unusedHours: null,
    };
  }
  const available = totalAvailableHours(row.ppl, row.mo, hoursPerMonth);
  const utilizationPct = parseUtilizationPercent(row.bill);
  if (available == null || utilizationPct == null) {
    return {
      available,
      utilizationPct,
      hoursUsed: null,
      unusedPct: null,
      unusedHours: null,
    };
  }
  const hoursUsed = (available * utilizationPct) / 100;
  const unusedHours = Math.max(0, available - hoursUsed);
  const unusedPct = 100 - utilizationPct;
  return { available, utilizationPct, hoursUsed, unusedPct, unusedHours };
}

export function formatUtilizationHours(
  value: number | null,
  mode: 'live' | 'preview',
  focused: boolean,
  raw?: string,
): string {
  if (focused && raw !== undefined) return raw;
  if (value == null || !Number.isFinite(value)) return '';
  if (mode === 'live') return String(Math.round(value));
  return String(Math.round(value * 100) / 100);
}

export function formatUtilizationPercentDisplay(
  value: number | null,
  mode: 'live' | 'preview',
  focused: boolean,
  rawBill?: string,
): string {
  if (focused && rawBill !== undefined) return rawBill;
  if (value == null || !Number.isFinite(value)) return '';
  if (mode === 'live') return String(Math.round(value));
  return String(Math.round(value * 100) / 100);
}

function billFromHoursUsed(available: number, hoursUsed: number): number {
  if (available <= 0) return 0;
  return clampUtilizationPercent((hoursUsed / available) * 100);
}

function billFromUnusedHours(available: number, unusedHours: number): number {
  if (available <= 0) return 0;
  const used = available - unusedHours;
  return billFromHoursUsed(available, used);
}

function hasPositiveEffort(row: ResourceRow): boolean {
  const p = parseEffortQuantity(row.ppl);
  const m = parseEffortQuantity(row.mo);
  return p != null && m != null && p > 0 && m > 0;
}

function defaultBillIfEmpty(row: ResourceRow): ResourceRow {
  if ((row.bill === '' || row.bill == null) && hasPositiveEffort(row)) {
    return { ...row, bill: '100', covered: row.covered === 'Yes' || row.covered === 'No' ? '' : row.covered };
  }
  return row;
}

export function applyUtilizationRelatedField(
  row: ResourceRow,
  field: UtilizationEditField | 'ppl' | 'mo',
  rawValue: string,
  hoursPerMonth: number,
): ResourceRow {
  const hpm = resolveHoursPerMonth(hoursPerMonth);

  if (field === 'ppl' || field === 'mo') {
    let next: ResourceRow = { ...row, [field]: rawValue };
    next = defaultBillIfEmpty(next);
    return next;
  }

  if (field === 'bill') {
    return { ...row, bill: rawValue };
  }

  const available = totalAvailableHours(row.ppl, row.mo, hpm);
  if (rawValue.trim() === '') {
    return { ...row, bill: '' };
  }
  const n = Number(rawValue);
  if (!Number.isFinite(n) || available == null || available <= 0) {
    return row;
  }

  if (field === 'hoursUsed') {
    const clamped = Math.min(available, Math.max(0, n));
    return { ...row, bill: String(Math.round(billFromHoursUsed(available, clamped) * 10000) / 10000) };
  }
  if (field === 'unused') {
    const unusedPct = clampUtilizationPercent(n);
    return { ...row, bill: String(Math.round((100 - unusedPct) * 10000) / 10000) };
  }
  if (field === 'unusedHrs') {
    const clamped = Math.min(available, Math.max(0, n));
    return { ...row, bill: String(Math.round(billFromUnusedHours(available, clamped) * 10000) / 10000) };
  }
  return row;
}