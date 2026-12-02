import { resolveReferenceCost, resolveReferencePrice } from '../domain/calc';
import type { AppDatabase, ResourceRow } from '../domain/types';

const CLASS_FIELDS = new Set(['cat', 'role', 'exp']);

/** Apply master defaults for new/incomplete rows; preserve effective rates when already set. */
export function applyMasterDefaultsOnEdit(
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
  field: string,
  db: AppDatabase,
): ResourceRow {
  if (!CLASS_FIELDS.has(field)) return row;
  const role = (row.role || row.roleLabel || '').trim();
  const exp = String(row.exp || '').trim();
  if (!row.cat.trim() || !role || !exp) return row;
  if (row.demoRateOverride || row.scenarioPinnedRate) return row;

  const refCost = resolveReferenceCost(side, row.cat, role, exp, db);
  const refPrice = resolveReferencePrice(side, row.cat, role, exp, db);
  if (refCost == null || refPrice == null) return row;

  const hasSaved = row.rateSnapshot != null;
  const classificationOnly = field === 'exp' && hasSaved;
  if (classificationOnly) {
    return row;
  }
  if (!hasSaved) {
    return {
      ...row,
      rateSnapshot: { cost: refCost.refCostPerHour, price: refPrice },
    };
  }
  return row;
}