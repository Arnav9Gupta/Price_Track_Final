import { resolveReferenceCost, resolveReferencePrice } from '../domain/calc';
import type { AppDatabase, ResourceRow } from '../domain/types';

const CLASS_FIELDS = new Set(['cat', 'role', 'exp']);

function clearClassificationRates(row: ResourceRow): ResourceRow {
  return {
    ...row,
    rateSnapshot: undefined,
    demoRateOverride: false,
    demoRateInputs: undefined,
    demoRateInputText: undefined,
    scenarioPinnedRate: false,
    source: undefined,
  };
}

/** Apply master defaults for new/incomplete rows; re-resolve after classification changes. */
export function applyMasterDefaultsOnEdit(
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
  field: string,
  db: AppDatabase,
): ResourceRow {
  if (!CLASS_FIELDS.has(field)) return row;

  let next = { ...row };
  if (field === 'cat') {
    next = clearClassificationRates({ ...next, role: '', exp: '', roleLabel: '' });
  } else if (field === 'role') {
    next = clearClassificationRates({ ...next, exp: '' });
  } else if (field === 'exp') {
    next = clearClassificationRates(next);
  }

  const role = (next.role || next.roleLabel || '').trim();
  const exp = String(next.exp || '').trim();
  if (!next.cat.trim() || !role || !exp) return next;
  const refCost = resolveReferenceCost(side, next.cat, role, exp, db);
  const refPrice = resolveReferencePrice(side, next.cat, role, exp, db);
  if (refCost == null || refPrice == null) return next;

  return {
    ...next,
    rateSnapshot: { cost: refCost.refCostPerHour, price: refPrice },
    rateCurrency: 'USD',
    source: db.costMasterConfigured ? 'Pricing Master' : next.source,
  };
}

/** Live Mode: hydrate Price ($/hr) from Pricing Master map; cost is resolved separately via API. */
export function applyLivePriceMasterOnEdit(
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
  field: string,
  db: AppDatabase,
): ResourceRow {
  if (!CLASS_FIELDS.has(field)) return row;
  const role = (row.role || row.roleLabel || '').trim();
  const exp = String(row.exp || '').trim();
  if (!row.cat.trim() || !role || !exp) return row;
  if (
    row.demoRateOverride &&
    row.demoRateInputs?.price != null &&
    Number.isFinite(Number(row.demoRateInputs.price))
  ) {
    return row;
  }
  const refPrice = resolveReferencePrice(side, row.cat, role, exp, db);
  if (refPrice == null) return row;
  const snap = { ...(row.rateSnapshot ?? {}) };
  snap.price = refPrice;
  return {
    ...row,
    rateSnapshot: snap,
    rateCurrency: row.rateCurrency ?? 'USD',
    source: row.source ?? (db.costMasterConfigured ? 'Pricing Master' : undefined),
  };
}