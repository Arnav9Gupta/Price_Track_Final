import type { AppDatabase, ResourceRow } from '../domain/types';
import { resolvePersistableRates } from './liveResourceRates';
import {
  isLiveCategory,
  isLiveExperience,
  isLiveRole,
  isLiveUnusedCovered,
  LIVE_RESOURCE_PLACEHOLDERS,
  normalizeLiveExperience,
} from './liveResourceOptions';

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
  const cat = row.cat.trim();
  if (!cat || !isLiveCategory(cat)) {
    return !cat || isLiveCategory(cat)
      ? `${LIVE_RESOURCE_PLACEHOLDERS.cat} is required`
      : `Category is not on the Live roster — choose ${LIVE_RESOURCE_PLACEHOLDERS.cat}`;
  }
  const role = (row.role || row.roleLabel || '').trim();
  if (!role || !isLiveRole(role)) {
    return !role || isLiveRole(role)
      ? `${LIVE_RESOURCE_PLACEHOLDERS.role} is required`
      : `Role is not on the Live roster — choose ${LIVE_RESOURCE_PLACEHOLDERS.role} (stored value is unchanged until you save a valid selection)`;
  }
  const exp = normalizeLiveExperience(row.exp);
  if (!exp || !isLiveExperience(exp)) {
    return !exp || isLiveExperience(exp)
      ? `${LIVE_RESOURCE_PLACEHOLDERS.exp} is required`
      : `Experience is not on the Live roster — choose ${LIVE_RESOURCE_PLACEHOLDERS.exp} (stored value is unchanged until you save a valid selection)`;
  }
  const people = Number(row.ppl);
  const months = Number(row.mo);
  if (!Number.isFinite(people) || people <= 0) return 'People must be greater than zero';
  if (!Number.isFinite(months) || months <= 0) return 'Months must be greater than zero';
  const bill = billabilityFraction(row);
  if (bill == null || bill < 0 || bill > 1) return 'Billability must be between 0 and 100%';
  if (bill < 1) {
    const covered = row.covered || '';
    if (!covered) return `${LIVE_RESOURCE_PLACEHOLDERS.covered} is required when billability is below 100%`;
    if (!isLiveUnusedCovered(covered)) return 'Unused capability coverage must be Yes or No';
  }
  if (side !== 'Onshore' && side !== 'Offshore') return 'Invalid delivery side';
  return null;
}

export function rowToCreatePayload(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db?: AppDatabase,
  opts?: { live?: boolean },
) {
  const liveAuthoritative = opts?.live === true;
  const bill = billabilityFraction(row);
  const err = validateResourceRow(row, side);
  if (err) throw new Error(err);
  const payload: Record<string, unknown> = {
    delivery_side: side,
    category_snapshot: row.cat.trim(),
    role_ref: (row.role || row.roleLabel || '').trim(),
    experience_snapshot: normalizeLiveExperience(row.exp),
    location_type: row.location?.trim() || null,
    people: String(Number(row.ppl)),
    months: String(Number(row.mo)),
    billability_pct: String(bill),
    unused_capacity_covered: row.covered === 'Yes' || bill === 1,
    notes: row.notes?.trim() || null,
  };
  let price = row.rateSnapshot?.price ?? row.demoRateInputs?.price;
  let fromMaster = false;
  if (db && (price == null || !Number.isFinite(Number(price)))) {
    const resolved = resolvePersistableRates(row, side, db);
    if (price == null || !Number.isFinite(Number(price))) price = resolved.price;
    fromMaster = resolved.fromMaster;
  }
  if (!liveAuthoritative && !db?.costMasterConfigured) {
    const cost = row.rateSnapshot?.cost ?? row.demoRateInputs?.cost;
    if (cost != null && Number.isFinite(Number(cost))) payload.effective_cost_rate = String(cost);
  }
  if (price != null && Number.isFinite(Number(price))) payload.effective_price_rate = String(price);
  const hasRate =
    payload.effective_cost_rate !== undefined && payload.effective_price_rate !== undefined;
  // rate_source_ref and Pricing Master provenance are resolved on the server from authorized master data.
  void fromMaster;
  const storedCurrency = row.rateCurrency?.trim().toUpperCase();
  if (storedCurrency && storedCurrency.length === 3) {
    payload.rate_currency = storedCurrency;
  } else if (hasRate) {
    // Live Onshore/Offshore tables are USD $/hr; do not infer when no rates are persisted.
    payload.rate_currency = 'USD';
  }
  return payload;
}

export function rowToPatchPayload(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db?: AppDatabase,
  opts?: { live?: boolean },
) {
  return rowToCreatePayload(row, side, db, opts);
}

/** Minimal PATCH for rate persistence — does not send structural resource fields. */
export function rowToRateOnlyPatchPayload(
  row: ResourceRow,
  side: 'Onshore' | 'Offshore',
  db?: AppDatabase,
  opts?: { live?: boolean },
) {
  const liveAuthoritative = opts?.live === true;
  const err = validateResourceRow(row, side);
  if (err) throw new Error(err);
  const { cost, price } = resolvePersistableRates(row, side, db!);
  if (price == null) {
    throw new Error('Resolved effective price rate is required for rate-only persistence');
  }
  const payload: Record<string, unknown> = {
    effective_price_rate: String(price),
  };
  if (!liveAuthoritative && !db!.costMasterConfigured && cost != null) {
    payload.effective_cost_rate = String(cost);
  }
  const storedCurrency = row.rateCurrency?.trim().toUpperCase();
  if (storedCurrency && storedCurrency.length === 3) {
    payload.rate_currency = storedCurrency;
  } else {
    payload.rate_currency = 'USD';
  }
  return payload;
}