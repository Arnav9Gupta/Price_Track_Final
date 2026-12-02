/** Live vs Preview display formatting — calculations stay full precision. */
import type { AppDataMode } from '../context/AppDataContext';
import { money, pc, rt } from '../domain/format';
import { liveCount, liveMoney, livePctDisplay, livePctFromFraction, liveRate } from './liveFormatNumbers';

export function displayMoney(n: number | null | undefined, mode: AppDataMode = 'preview'): string {
  if (n == null || !Number.isFinite(n)) return money(n);
  return mode === 'live' ? liveMoney(n) : money(n);
}

export function displayPcFraction(n: number | null | undefined, mode: AppDataMode = 'preview'): string {
  if (n == null || !Number.isFinite(n)) return pc(n);
  return mode === 'live' ? livePctFromFraction(n) : pc(n);
}

export function displayRate(n: number | null | undefined, mode: AppDataMode = 'preview'): string {
  if (n == null || !Number.isFinite(n)) return '—';
  return mode === 'live' ? liveRate(n) : rt(n);
}

export function displayCount(n: number | string | null | undefined, mode: AppDataMode = 'preview'): string {
  if (n === '' || n == null) return '—';
  const num = typeof n === 'number' ? n : Number(n);
  if (!Number.isFinite(num)) return String(n);
  return mode === 'live' ? liveCount(num) : String(n);
}

export function displayPctWhole(n: number | null | undefined, mode: AppDataMode = 'preview'): string {
  if (n == null || !Number.isFinite(n)) return '—';
  return mode === 'live' ? livePctDisplay(n) : n.toLocaleString('en-US', { maximumFractionDigits: 2 }) + '%';
}

/** Normalized GM ratio (e.g. 0.71) — display as whole % without rounding stored ratio. */
export function displayGmRatio(ratio: number | null | undefined, mode: AppDataMode = 'preview'): string {
  if (ratio == null || !Number.isFinite(ratio)) return '—';
  if (mode === 'live') return `${Math.round(ratio * 100)}%`;
  return (ratio * 100).toFixed(1) + '%';
}

export function displayCmDeltaPp(deltaFraction: number, mode: AppDataMode = 'preview'): string {
  const pp = Math.abs(deltaFraction * 100);
  const rounded = mode === 'live' ? Math.round(pp) : Math.round(pp * 10) / 10;
  return `${rounded} pp`;
}