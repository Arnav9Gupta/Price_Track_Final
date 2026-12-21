import { describe, expect, it } from 'vitest';
import {
  benchApiFractionToUiPercent,
  benchUiIsMissing,
  benchUiPercentToApiFraction,
} from './liveBenchAssumptions';
import { resourcesDirty } from './liveResourceBaseline';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';
import type { WorkCopy } from '../domain/types';

describe('bench loading fraction ↔ UI percent', () => {
  it('hydrates persisted 0.0500 to UI 5', () => {
    expect(benchApiFractionToUiPercent('0.0500')).toBe(5);
    expect(benchApiFractionToUiPercent(0.05)).toBe(5);
  });

  it('hydrates persisted 0.1000 to UI 10', () => {
    expect(benchApiFractionToUiPercent('0.1000')).toBe(10);
  });

  it('preserves legitimate zero', () => {
    expect(benchApiFractionToUiPercent(0)).toBe(0);
    expect(benchApiFractionToUiPercent('0.0000')).toBe(0);
    expect(benchUiPercentToApiFraction(0)).toBe('0');
  });

  it('does not treat missing bench as zero', () => {
    expect(benchApiFractionToUiPercent(null)).toBe('');
    expect(benchApiFractionToUiPercent(undefined)).toBe('');
    expect(benchApiFractionToUiPercent('')).toBe('');
    expect(benchUiIsMissing('')).toBe(true);
    expect(benchUiIsMissing(0)).toBe(false);
    expect(benchUiPercentToApiFraction('')).toBe(null);
  });

  it('round-trips UI percent through Save Draft API fraction', () => {
    expect(benchUiPercentToApiFraction(5)).toBe('0.05');
    expect(benchUiPercentToApiFraction('5')).toBe('0.05');
    expect(benchApiFractionToUiPercent(benchUiPercentToApiFraction(5))).toBe(5);
  });

  it('treats bench-only edits as dirty and includes them in financial calculate', () => {
    const baseline: WorkCopy = { on: [], off: [], bench: 5, odc: [] };
    const edited: WorkCopy = { ...baseline, bench: 10 };
    expect(resourcesDirty(edited, JSON.stringify([baseline.on, baseline.off, baseline.bench]))).toBe(true);
    const body = buildFinancialCalculateBody(edited);
    expect(body.bench_loading_pct).toBe('0.1');
  });
});
