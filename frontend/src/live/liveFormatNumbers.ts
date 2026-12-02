/** Live Mode display rounding (calculation keeps full precision). */

export function liveMoney(n: number | null | undefined): string {
  return n == null || !Number.isFinite(n) ? '—' : '$' + Math.round(n).toLocaleString('en-US');
}

export function liveRate(n: number | null | undefined): string {
  return n == null || !Number.isFinite(n) ? '—' : '$' + Math.round(n).toLocaleString('en-US');
}

export function livePctFromFraction(n: number | null | undefined): string {
  return n == null || !Number.isFinite(n) ? '—' : `${Math.round(n * 100)}%`;
}

export function livePctDisplay(n: number | null | undefined): string {
  return n == null || !Number.isFinite(n) ? '—' : `${Math.round(n)}%`;
}

export function liveCount(n: number | null | undefined): string {
  return n == null || !Number.isFinite(n) ? '—' : String(Math.round(n));
}