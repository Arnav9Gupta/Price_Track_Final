/** Client-side parity helpers for the financial calculation contract. */

export function applyColaDiscount(baseRevenue: number, colaFraction: number, discountFraction: number): number {
  const afterCola = baseRevenue * (1 + colaFraction);
  return afterCola * (1 - discountFraction);
}

export function regionalCmPct(resourceCost: number, revenue: number): number | null {
  if (!Number.isFinite(resourceCost) || !Number.isFinite(revenue) || revenue <= 0) return null;
  return ((revenue - resourceCost) / revenue) * 100;
}

export function actualGmPct(cmFraction: number | null, normalizedRatio: number | null): number | null {
  if (cmFraction == null || normalizedRatio == null) return null;
  return cmFraction * normalizedRatio * 100;
}