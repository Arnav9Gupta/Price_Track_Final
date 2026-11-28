export function esc(s: unknown): string {
  return String(s == null ? '' : s).replace(/[&<>"]/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' } as Record<string, string>)[c] ?? c,
  );
}

export function clone<T>(o: T): T {
  return JSON.parse(JSON.stringify(o)) as T;
}

export function money(n: number | null | undefined): string {
  return n == null ? '—' : '$' + Math.round(n).toLocaleString('en-US');
}

export function rt(n: number): string {
  return '$' + Number(n).toFixed(2);
}

export function pc(n: number | null | undefined): string {
  return n == null ? '—' : (n * 100).toFixed(1) + '%';
}

import { BASE_TS } from './constants';

export function T(h: number): string {
  return new Date(BASE_TS - h * 36e5).toISOString();
}

export function fT(t: string): string {
  return new Date(t).toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
}

let rowSeed = 0;
export function newRowId(): string {
  return 'r' + ++rowSeed + Math.random().toString(36).slice(2, 5);
}

export function resetRowIdSeed(): void {
  rowSeed = 0;
}