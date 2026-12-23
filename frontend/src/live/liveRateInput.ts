import { calcRow } from '../domain/calc';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { demoInputKind } from './resourceTableColumns';
import type { AppDataMode } from '../context/AppDataContext';

export function applyDemoRateFieldChange(
  row: ResourceRow,
  kind: 'cost' | 'price',
  value: string,
  mode: AppDataMode,
): ResourceRow {
  if (kind === 'cost' && mode === 'live') return row;
  const next: ResourceRow = {
    ...row,
    demoRateOverride: true,
    demoRateInputText: { ...(row.demoRateInputText ?? {}), [kind]: value },
  };

  if (value === '' || value === '-') {
    next.demoRateInputs = { ...(row.demoRateInputs ?? {}), [kind]: null };
    if (mode === 'live' && row.rateSnapshot) {
      const snap = { ...row.rateSnapshot };
      delete snap[kind];
      const hasSnap =
        (snap.cost != null && Number.isFinite(snap.cost)) ||
        (snap.price != null && Number.isFinite(snap.price));
      next.rateSnapshot = hasSnap ? snap : undefined;
    }
    return next;
  }

  const parsed = Number(value);
  if (Number.isFinite(parsed)) {
    next.demoRateInputs = { ...(row.demoRateInputs ?? {}), [kind]: parsed };
    if (mode === 'live') {
      const snap = { ...(row.rateSnapshot ?? {}) };
      snap[kind] = parsed;
      next.rateSnapshot = snap;
    }
  } else {
    next.demoRateInputs = { ...(row.demoRateInputs ?? {}), [kind]: null };
  }
  return next;
}

export function rateInputDisplayValue(
  side: 'Onshore' | 'Offshore',
  r: ResourceRow,
  colKey: string,
  db: AppDatabase,
): string {
  const kind = demoInputKind(side, colKey);
  if (!kind) return '';
  const text = r.demoRateInputText;
  if (text && Object.prototype.hasOwnProperty.call(text, kind)) {
    return text[kind] ?? '';
  }
  if (r.demoRateOverride) {
    const manual = r.demoRateInputs?.[kind];
    if (manual != null && Number.isFinite(Number(manual))) return String(manual);
    return '';
  }
  const manual = r.demoRateInputs?.[kind];
  if (manual != null && Number.isFinite(Number(manual))) return String(manual);
  const x = calcRow(side, r, db);
  const val = kind === 'cost' ? x.m?.cost : x.m?.price;
  if (val != null && Number.isFinite(val)) return String(val);
  return '';
}