/** Regression fixture from Live PT5A-2026-0003 V1 — blocked status, empty calculation blockers. */
export const LIVE_PT5A_BLOCKED_PROVISIONAL_FIXTURE = {
  status: 'blocked',
  blockers: [],
  warnings: ['FIN-12: calculations use full decimal precision; UI may round for display'],
  provisional_regions: {
    Onshore: { resource_cost: '84480.000', revenue: '161280.000' },
    Offshore: { resource_cost: '306240.000', revenue: '636288.000' },
  },
  provisional_bench_cost: '19536.00000',
  provisional_bench_base_cost: '19536.00000',
  provisional_chargeable_unused_cost: '0',
  saved_additional_cost: '2.0000',
  provisional_total_cost: '410258.00000',
  provisional_total_revenue: '821495.04000',
  provisional_overall_cm_pct: '0.500595889172988798569009010693479050098707838820304989303405',
  total_cost: null,
  total_revenue: null,
  cm_pct: null,
  quote_blockers: [
    'FIN-12: non-USD FX and display rounding policy not established for official quote',
    'SQL read consistency: snapshot isolation not verified for official quote',
  ],
} as const;