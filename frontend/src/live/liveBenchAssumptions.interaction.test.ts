import { describe, expect, it } from 'vitest';
import {
  benchApiFractionToUiPercent,
  benchUiIsMissing,
  benchUiPercentToApiFraction,
} from './liveBenchAssumptions';
import { benchAssumptionDirty, captureBenchBaseline, resourcesDirty } from './liveResourceBaseline';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';
import type { WorkCopy } from '../domain/types';

const UI_TO_API: [number, string][] = [
  [0, '0'],
  [0.1, '0.001'],
  [0.5, '0.005'],
  [1, '0.01'],
  [5, '0.05'],
  [10, '0.1'],
  [100, '1'],
];

const API_TO_UI: [string, number][] = [
  ['0', 0],
  ['0.001', 0.1],
  ['0.005', 0.5],
  ['0.01', 1],
  ['0.05', 5],
  ['0.1', 10],
  ['1', 100],
];

describe('bench loading fraction ↔ UI percent', () => {
  it.each(UI_TO_API)('converts UI %s to API fraction %s', (ui, api) => {
    expect(benchUiPercentToApiFraction(ui)).toBe(api);
    expect(benchUiPercentToApiFraction(String(ui))).toBe(api);
  });

  it.each(API_TO_UI)('converts API fraction %s to UI %s', (api, ui) => {
    expect(benchApiFractionToUiPercent(api)).toBe(ui);
  });

  it('does not treat sub-1 UI values as API fractions', () => {
    expect(benchUiPercentToApiFraction(0.5)).toBe('0.005');
    expect(benchUiPercentToApiFraction(1)).toBe('0.01');
    expect(benchApiFractionToUiPercent(1.5)).toBe('');
  });

  it('hydrates persisted 0.0500 to UI 5', () => {
    expect(benchApiFractionToUiPercent('0.0500')).toBe(5);
    expect(benchApiFractionToUiPercent(0.05)).toBe(5);
  });

  it('preserves legitimate zero and missing', () => {
    expect(benchApiFractionToUiPercent(0)).toBe(0);
    expect(benchUiPercentToApiFraction(0)).toBe('0');
    expect(benchApiFractionToUiPercent(null)).toBe('');
    expect(benchUiPercentToApiFraction('')).toBe(null);
    expect(benchUiIsMissing('')).toBe(true);
    expect(benchUiIsMissing(0)).toBe(false);
  });

  it('rejects invalid and out-of-range values', () => {
    expect(benchUiPercentToApiFraction(-1)).toBe(null);
    expect(benchUiPercentToApiFraction(101)).toBe(null);
    expect(benchApiFractionToUiPercent(1.5)).toBe('');
    expect(benchApiFractionToUiPercent(-0.1)).toBe('');
    expect(benchUiPercentToApiFraction('   ')).toBe(null);
  });

  it('treats bench-only edits as assumption dirty and includes them in financial calculate', () => {
    const baseline: WorkCopy = { on: [], off: [], bench: 5, odc: [] };
    const edited: WorkCopy = { ...baseline, bench: 10 };
    expect(resourcesDirty(edited, JSON.stringify([baseline.on, baseline.off]))).toBe(false);
    expect(resourcesDirty(edited, JSON.stringify([baseline.on, baseline.off, baseline.bench]))).toBe(false);
    expect(benchAssumptionDirty(edited, captureBenchBaseline(baseline))).toBe(true);
    const body = buildFinancialCalculateBody(edited);
    expect(body.bench_loading_pct).toBe('0.1');
  });
});