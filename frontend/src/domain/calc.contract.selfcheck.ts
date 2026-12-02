/** Mandatory numerical contract checks (sections 35–36). */
import assert from 'node:assert/strict';
import { calcRow, resolveReferenceCost, totals } from './calc';
import { odcResult } from './odc';
import { applyColaDiscount } from './financialContract';
import type { AppDatabase, ResourceRow } from './types';
import { HPM } from './constants';

const baseRow = (): ResourceRow => ({
  id: 'r1',
  cat: 'Analytics',
  role: 'Analyst',
  exp: '3-5 yrs',
  ppl: '1',
  mo: '1',
  bill: '80',
  covered: 'Yes',
  rateSnapshot: { cost: 50, price: 100 },
});

// Test 1 — Unused Capacity
{
  const yes = calcRow('Onshore', { ...baseRow(), covered: 'Yes' });
  const no = calcRow('Onshore', { ...baseRow(), covered: 'No' });
  assert.equal(yes.cost, 8000);
  assert.equal(no.cost, 6400);
  assert.equal(yes.rev, 12800);
  assert.equal(no.rev, 12800);
}

// Test 2 — Annual CTC independence
{
  const row = { ...baseRow(), rateSnapshot: { cost: 60, price: 100 } };
  const db: AppDatabase = { costMaster: {} };
  const dbWithMaster: AppDatabase = {
    costMaster: { 'Onshore|Analytics|Analyst|3-5 yrs': { cost: 60, by: 'test', ts: '' } },
    costMasterConfigured: true,
  };
  const ref0 = resolveReferenceCost('Onshore', row.cat, row.role, row.exp, dbWithMaster);
  assert.equal(ref0!.annualCtc, 124800);
  row.demoRateInputs = { cost: 75, price: 120 };
  const x = calcRow('Onshore', row, dbWithMaster);
  assert.equal(x.m?.v?.ctc, 124800);
  row.exp = '6-9 yrs';
  const db2: AppDatabase = {
    ...dbWithMaster,
    costMaster: { ...dbWithMaster.costMaster, 'Onshore|Analytics|Analyst|6-9 yrs': { cost: 72, by: 'test', ts: '' } },
  };
  const ref1 = resolveReferenceCost('Onshore', row.cat, row.role, row.exp, db2);
  const x2 = calcRow('Onshore', row, db2);
  assert.equal(x2.m?.v?.ctc, ref1!.annualCtc);
  assert.equal(x2.m?.cost, 75);
}

// Test 3 — Missing reference; valid cost/revenue
{
  const row: ResourceRow = {
    id: 'm1',
    cat: 'BI',
    role: 'Lead Analyst',
    exp: '0-2 yrs',
    ppl: '2',
    mo: '6',
    bill: '100',
    covered: 'Yes',
    rateSnapshot: { cost: 60, price: 100 },
  };
  const x = calcRow('Onshore', row, { costMaster: {}, costMasterConfigured: true });
  assert.equal(x.refMissing, true);
  assert.equal(x.cost, 2 * 6 * HPM * 60);
  assert.equal(x.rev, 2 * 6 * HPM * 100);
  assert.equal(x.err, undefined);
}

// Test 4 — Additional Costs
{
  const rows = [
    { item: 'Leadership Oversight', quantity: 2, unitCost: 100, months: 6 },
    { item: 'Cost Allocations', quantity: 1, unitCost: 200, months: 6 },
    { item: 'Organization-Wide Costs', quantity: 4, unitCost: 50, months: 6 },
    { item: 'Billing & Invoicing Costs', quantity: 2, unitCost: 25, months: 6 },
  ].map((r) => ({ ...r, notes: '' }));
  assert.equal(odcResult(rows).cost, 3900);
}

// Test 6 — COLA before discount
{
  const net = applyColaDiscount(100_000, 0.07, 0.05);
  assert.equal(net, 101_650);
}

// Test 8 — Fixed overhead boundary
{
  const warn = (cost: number) =>
    calcRow('Onshore', {
      ...baseRow(),
      originalSavedCost: 80,
      demoRateInputs: { cost, price: 100 },
    }).fixedOverheadWarning;
  assert.equal(warn(41), false);
  assert.equal(warn(40), true);
  assert.equal(warn(39), true);
}

console.log('calc.contract.selfcheck: ok');