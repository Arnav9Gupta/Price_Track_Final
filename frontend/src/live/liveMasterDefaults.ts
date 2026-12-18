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
  if (next.demoRateOverride) return next;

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