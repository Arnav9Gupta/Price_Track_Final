import type { LiveFinancialView } from './liveFinancial';

/** True when the backend returned a complete provisional workspace calculation. */
export function hasCompleteProvisionalTotals(fin: LiveFinancialView): boolean {
  const cost = fin.provisionalCost;
  const revenue = fin.provisionalRevenue;
  const cm = fin.provisionalCm;
  return (
    cost != null &&
    Number.isFinite(cost) &&
    revenue != null &&
    Number.isFinite(revenue) &&
    cm != null &&
    Number.isFinite(cm)
  );
}

/** Calculation blockers prevent showing provisional totals; quote blockers do not. */
export function calculationBlocked(fin: LiveFinancialView): boolean {
  return fin.blockers.length > 0 || !hasCompleteProvisionalTotals(fin);
}

export function provisionalCalculationDisplayable(fin: LiveFinancialView | null): boolean {
  if (!fin) return false;
  return !calculationBlocked(fin);
}

export function officialQuoteBlocked(fin: LiveFinancialView): boolean {
  return fin.quoteBlockers.length > 0 || fin.totalRevenue == null || fin.totalCost == null;
}