/** Working-draft bench loading: SQL/API fraction (0.05) ↔ UI percent (5). Convert once at the boundary. */

export function benchApiFractionToUiPercent(value: unknown): string | number {
  if (value == null || value === '') return '';
  const n = Number(value);
  if (!Number.isFinite(n) || n < 0) return '';
  if (n === 0) return 0;
  if (n > 0 && n <= 1) {
    const pct = n * 100;
    return Number.isInteger(pct) ? pct : Number(pct.toFixed(4));
  }
  if (n <= 100) return n;
  return '';
}

export function benchUiPercentToApiFraction(value: unknown): string | null {
  if (value == null || value === '') return null;
  const n = Number(typeof value === 'string' ? value.trim() : value);
  if (!Number.isFinite(n) || n < 0) return null;
  const fraction = n > 1 ? n / 100 : n;
  if (fraction > 1) return null;
  return String(fraction);
}

export function benchUiIsMissing(value: unknown): boolean {
  if (value == null) return true;
  if (typeof value === 'string' && value.trim() === '') return true;
  return false;
}
