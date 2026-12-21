/** Working-draft bench loading: SQL/API fraction (0–1) ↔ UI percent (0–100). Convert once at the boundary. */

export function benchApiFractionToUiPercent(value: unknown): string | number {
  if (value == null || value === '') return '';
  const n = Number(value);
  if (!Number.isFinite(n) || n < 0 || n > 1) return '';
  if (n === 0) return 0;
  const pct = n * 100;
  return Number.isInteger(pct) ? pct : Number(pct.toFixed(4));
}

export function benchUiPercentToApiFraction(value: unknown): string | null {
  if (value == null || value === '') return null;
  const raw = typeof value === 'string' ? value.trim() : value;
  if (raw === '') return null;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0 || n > 100) return null;
  return String(n / 100);
}

export function benchUiIsMissing(value: unknown): boolean {
  if (value == null) return true;
  if (typeof value === 'string' && value.trim() === '') return true;
  return false;
}