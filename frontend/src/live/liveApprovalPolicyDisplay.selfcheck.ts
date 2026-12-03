/** Integration-style check: governance band shapes → expected Approval Policy labels (mirrors backend). */
import assert from 'node:assert/strict';

type Band = {
  revenue_min?: number | null;
  revenue_max?: number | null;
  min_inclusive?: boolean | number | null;
  max_inclusive?: boolean | number | null;
  gm_min?: number | null;
  gm_max?: number | null;
  gm_min_inclusive?: boolean | number | null;
  gm_max_inclusive?: boolean | number | null;
  priority?: number;
  approver_sequence?: string[];
};

function inclusiveFlag(value: boolean | number | null | undefined, defaultValue: boolean): boolean {
  if (value === null || value === undefined) return defaultValue;
  return Boolean(value);
}

function normalizeBand(band: Band): Band {
  const row = { ...band };
  if (row.gm_min_inclusive == null && row.gm_min != null && row.gm_max == null) row.gm_min_inclusive = false;
  else if (row.gm_min_inclusive == null) row.gm_min_inclusive = true;
  if (row.gm_max_inclusive == null && row.gm_max != null && row.gm_min == null) row.gm_max_inclusive = true;
  else if (row.gm_max_inclusive == null) row.gm_max_inclusive = true;
  return row;
}

function formatGm(band: Band): string {
  const b = normalizeBand(band);
  if (b.gm_min == null && b.gm_max == null) return 'Any GM';
  if (b.gm_min != null && b.gm_max == null) {
    const inc = inclusiveFlag(b.gm_min_inclusive, true);
    return `GM ${inc ? '≥' : '>'} ${Math.round(b.gm_min * 100)}%`;
  }
  if (b.gm_max != null && b.gm_min == null) {
    const inc = inclusiveFlag(b.gm_max_inclusive, true);
    return `GM ${inc ? '≤' : '<'} ${Math.round(b.gm_max * 100)}%`;
  }
  return 'Ambiguous';
}

const bands9003: Band[] = [
  { revenue_max: 250000, max_inclusive: 0, gm_min: null, gm_max: null, approver_sequence: ['sales_lead'] },
  {
    revenue_min: 250000,
    revenue_max: 1000000,
    min_inclusive: 1,
    max_inclusive: 1,
    gm_min: 0.5,
    gm_min_inclusive: 0,
    approver_sequence: ['bu_head', 'sales_lead'],
  },
  {
    revenue_min: 250000,
    revenue_max: 1000000,
    min_inclusive: 1,
    max_inclusive: 1,
    gm_max: 0.5,
    gm_max_inclusive: 1,
    approver_sequence: ['bu_head', 'sales_lead', 'evp'],
  },
  { revenue_min: 1000000, min_inclusive: 0, gm_min: null, gm_max: null, approver_sequence: ['bu_head', 'sales_lead', 'evp'] },
];

assert.equal(formatGm(bands9003[0]), 'Any GM');
assert.equal(formatGm(bands9003[1]), 'GM > 50%');
assert.equal(formatGm(bands9003[2]), 'GM ≤ 50%');
assert.equal(formatGm(bands9003[3]), 'Any GM');

console.log('liveApprovalPolicyDisplay.selfcheck: ok');