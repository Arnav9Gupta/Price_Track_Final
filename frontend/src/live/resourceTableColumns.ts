import type { ResourceRow } from '../domain/types';
import { ANNUAL_HOURS } from '../domain/constants';
import { calcRow, type CalcRowResult } from '../domain/calc';

export type ResourceSide = 'Onshore' | 'Offshore';

/** Map column key to cost / price / CTC semantics (same math for both delivery sides). */
export function columnRateKind(
  side: ResourceSide,
  key: string,
): 'cost' | 'price' | 'ctc' | null {
  if (key === 'ctc') return 'ctc';
  if (side === 'Onshore') {
    if (key === 'c1') return 'cost';
    if (key === 'rph') return 'price';
  } else {
    if (key === 'rph') return 'cost';
    if (key === 'c1') return 'price';
  }
  return null;
}

export function isRateInputColumn(side: ResourceSide, key: string): boolean {
  return columnRateKind(side, key) === 'cost' || columnRateKind(side, key) === 'price';
}

export function effectiveCostPrice(x: CalcRowResult): { cost: number | null; price: number | null } {
  const cost = x.m?.cost;
  const price = x.m?.price;
  return {
    cost: cost != null && Number.isFinite(cost) ? cost : null,
    price: price != null && Number.isFinite(price) ? price : null,
  };
}

export function annualCtcFromEffective(cost: number | null): number | null {
  if (cost == null || !Number.isFinite(cost)) return null;
  return Math.round(cost * ANNUAL_HOURS);
}

export function demoInputKind(side: ResourceSide, colKey: string): 'cost' | 'price' | null {
  return columnRateKind(side, colKey) === 'cost' || columnRateKind(side, colKey) === 'price'
    ? (columnRateKind(side, colKey) as 'cost' | 'price')
    : null;
}

export function rowCalc(side: ResourceSide, r: ResourceRow, db?: Parameters<typeof calcRow>[2]) {
  return calcRow(side, r, db);
}