import type { ResourceRow } from '../domain/types';

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function isPersistedResourceId(id: string): boolean {
  return UUID_RE.test(id);
}

export function billabilityFraction(row: ResourceRow): number | null {
  const raw = Number(row.bill);
  if (!Number.isFinite(raw)) return null;
  return raw > 1 ? raw / 100 : raw;
}

export function validateResourceRow(row: ResourceRow, side: 'Onshore' | 'Offshore'): string | null {
  const role = (row.role || row.roleLabel || '').trim();
  if (!role) return 'Role reference is required';
  const people = Number(row.ppl);
  const months = Number(row.mo);
  if (!Number.isFinite(people) || people <= 0) return 'People must be greater than zero';
  if (!Number.isFinite(months) || months <= 0) return 'Months must be greater than zero';
  const bill = billabilityFraction(row);
  if (bill == null || bill < 0 || bill > 1) return 'Billability must be between 0 and 100%';
  if (bill < 1 && !['Yes', 'No'].includes(row.covered || '')) return 'Unused capacity coverage must be Yes or No';
  if (side !== 'Onshore' && side !== 'Offshore') return 'Invalid delivery side';
  return null;
}

export function rowToCreatePayload(row: ResourceRow, side: 'Onshore' | 'Offshore') {
  const bill = billabilityFraction(row);
  const err = validateResourceRow(row, side);
  if (err) throw new Error(err);
  const payload: Record<string, unknown> = {
    delivery_side: side,
    role_ref: (row.role || row.roleLabel || '').trim(),
    experience_snapshot: row.exp?.trim() || null,
    location_type: row.location?.trim() || null,
    people: String(Number(row.ppl)),
    months: String(Number(row.mo)),
    billability_pct: String(bill),
    unused_capacity_covered: row.covered === 'Yes' || bill === 1,
    notes: row.notes?.trim() || null,
  };
  const cost = row.rateSnapshot?.cost ?? row.demoRateInputs?.cost;
  const price = row.rateSnapshot?.price ?? row.demoRateInputs?.price;
  if (cost != null && Number.isFinite(Number(cost))) payload.effective_cost_rate = String(cost);
  if (price != null && Number.isFinite(Number(price))) payload.effective_price_rate = String(price);
  return payload;
}

export function rowToPatchPayload(row: ResourceRow, side: 'Onshore' | 'Offshore') {
  return rowToCreatePayload(row, side);
}