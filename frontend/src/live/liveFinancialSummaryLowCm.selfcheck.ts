/** Integration-style path: workspace totals → warning state (mirrors FinancialSummary). */
import assert from 'node:assert/strict';
import { financialSummaryLiveCmState } from './liveFinancialSummaryCmDisplay';
import {
  LOW_OVERALL_CM_WARNING,
  overallCmLowWarning,
  resolveLiveOverallCmForWarning,
} from './liveLowContributionMargin';
import type { AppDatabase, PricingCase, Version, WorkCopy } from '../domain/types';

const db = { policy: { v: 1, cm: 0.5 }, costPerm: {}, cases: [], notifs: [], adminLog: [], importLog: {} } as AppDatabase;
const c = { id: 'c1', src: 500000 } as PricingCase;
const v = { n: 1, on: [], off: [], bench: '0', odc: [] } as unknown as Version;

function workWithOnshorePrice(price: number): WorkCopy {
  return {
    on: [
      {
        cat: 'Analytics',
        role: 'Analyst',
        exp: '3-5 yrs',
        ppl: '1',
        mo: '12',
        start: '1',
        end: '12',
        bill: '100',
        covered: 'No',
        demoRateInputs: { cost: 50, price },
        demoRateOverride: true,
      },
    ],
    off: [],
    bench: '0',
    odc: [],
    legacyODC: false,
    legacyAdditionalCost: 0,
  };
}

const loose = resolveLiveOverallCmForWarning(c, v, workWithOnshorePrice(500), db, {
  status: 'ok',
  blockers: [],
  provisional_overall_cm_pct: '0.15',
});
const tight = resolveLiveOverallCmForWarning(c, v, workWithOnshorePrice(50), db, {
  status: 'ok',
  blockers: [],
  provisional_overall_cm_pct: '0.08',
});
assert.ok(loose != null && loose > 0.1);
assert.ok(tight != null && tight <= 0.1);
assert.equal(overallCmLowWarning(loose), false);
assert.equal(overallCmLowWarning(tight), true);
assert.match(LOW_OVERALL_CM_WARNING, /upon successful submission/);

const looseUi = financialSummaryLiveCmState('live', loose);
const tightUi = financialSummaryLiveCmState('live', tight);
assert.equal(looseUi.lowCmWarning, false);
assert.equal(looseUi.showBanner, false);
assert.equal(tightUi.lowCmWarning, true);
assert.equal(tightUi.showBanner, true);
assert.match(tightUi.bannerText, /upon successful submission/);

console.log('liveFinancialSummaryLowCm.selfcheck: ok');