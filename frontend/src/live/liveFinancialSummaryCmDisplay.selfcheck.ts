/** FinancialSummary banner / red CM gates — mandatory acceptance thresholds. */
import assert from 'node:assert/strict';
import { financialSummaryLiveCmState } from './liveFinancialSummaryCmDisplay';

const cases: [number | null, boolean][] = [
  [0.15, false],
  [0.1001, false],
  [0.1, true],
  [0.08, true],
  [0, true],
  [-0.05, true],
  [null, false],
];

for (const [cm, expectWarn] of cases) {
  const s = financialSummaryLiveCmState('live', cm);
  assert.equal(s.lowCmWarning, expectWarn, `cm=${cm}`);
  assert.equal(s.showBanner, expectWarn);
}

assert.equal(financialSummaryLiveCmState('preview', 0.05).lowCmWarning, false);

console.log('liveFinancialSummaryCmDisplay.selfcheck: ok');