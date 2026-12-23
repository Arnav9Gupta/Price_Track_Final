import type { ResourceRow } from './types';
import { applyUtilizationRelatedField } from './resourceUtilization';

const UTIL_FIELDS = new Set(['bill', 'hoursUsed', 'unused', 'unusedHrs', 'ppl', 'mo']);

/** Shared Live / Preview / Simulator resource scalar edits (classification + utilization). */
export function patchResourceRowField(
  row: ResourceRow,
  field: string,
  value: string,
  hoursPerMonth: number,
): ResourceRow {
  if (UTIL_FIELDS.has(field)) {
    return applyUtilizationRelatedField(row, field as Parameters<typeof applyUtilizationRelatedField>[1], value, hoursPerMonth);
  }

  const next: ResourceRow = { ...row, [field]: value };
  if (field === 'cat') {
    next.role = '';
    next.exp = '';
  }
  if (field === 'role') next.exp = '';
  return next;
}