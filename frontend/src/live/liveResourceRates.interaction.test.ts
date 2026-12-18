import { describe, expect, it } from 'vitest';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { applyMasterDefaultsOnEdit } from './liveMasterDefaults';
import { rowToCreatePayload, validateResourceRow } from './liveResourcePayload';
import { resolvePersistableRates, validateResourceRates } from './liveResourceRates';
import { liveFinancialWarningsForDisplay } from './liveLowContributionMargin';
import { formatScenarioMetric } from './liveScenarioMappers';
import type { ScenarioEntry } from '../domain/types';

function dbWithBiMaster(): AppDatabase {
  return {
    cases: [],
    users: [],
    costMasterConfigured: true,
    costMaster: {
      'Onshore|BI|Analyst|10+ yrs': { cost: 52, price: 98, by: 'Pricing Master', ts: '' },
    },
  } as AppDatabase;
}

describe('Simulation resource rate capture', () => {
  it('applies pricing master when classification is complete', () => {
    const db = dbWithBiMaster();
    let row: ResourceRow = {
      id: 'new-1',
      cat: 'BI',
      role: '',
      exp: '',
      ppl: '3',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
    };
    row = applyMasterDefaultsOnEdit('Onshore', row, 'cat', db);
    row = { ...row, role: 'Analyst' };
    row = applyMasterDefaultsOnEdit('Onshore', row, 'role', db);
    row = { ...row, exp: '10+ yrs' };
    row = applyMasterDefaultsOnEdit('Onshore', row, 'exp', db);
    expect(row.rateSnapshot?.cost).toBe(52);
    expect(row.rateSnapshot?.price).toBe(98);
    expect(row.source).toBe('Pricing Master');
    const body = rowToCreatePayload(row, 'Onshore', db);
    expect(body.effective_cost_rate).toBe('52');
    expect(body.effective_price_rate).toBe('98');
    expect(body.rate_source_ref).toBe('Pricing Master');
  });

  it('clears stale rates when category changes', () => {
    const db = dbWithBiMaster();
    const row: ResourceRow = {
      id: 'x',
      cat: 'AIML',
      role: 'Senior Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '1',
      bill: '100',
      covered: 'No',
      notes: '',
      rateSnapshot: { cost: 55, price: 105 },
      scenarioPinnedRate: true,
    };
    const next = applyMasterDefaultsOnEdit('Onshore', row, 'cat', db);
    expect(next.rateSnapshot).toBeUndefined();
    expect(next.scenarioPinnedRate).toBe(false);
  });

  it('blocks save payload when master and manual rates are absent', () => {
    const row: ResourceRow = {
      id: 'new',
      cat: 'BI',
      role: 'Analyst',
      exp: '10+ yrs',
      ppl: '3',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
    };
    const db = { cases: [], users: [], costMasterConfigured: true, costMaster: {} } as AppDatabase;
    expect(validateResourceRates(row, 'Onshore', db)).toMatch(/Cost \$\/hr and Price \$\/hr are required/);
    expect(validateResourceRow(row, 'Onshore')).toBeNull();
    expect(resolvePersistableRates(row, 'Onshore', db).cost).toBeNull();
  });

  it('filters FIN-12 display rounding from warning banner list', () => {
    const warnings = liveFinancialWarningsForDisplay(
      ['FIN-12: calculations use full decimal precision; UI may round for display', 'Other note'],
      null,
    );
    expect(warnings).toEqual(['Other note']);
  });

  it('shows dash in metric cells when blockers exist', () => {
    const entry = {
      result: { cost: null, rev: null, cm: null, gm: null },
      financialBlockers: ['Onshore — BI Analyst (10+ yrs): Cost $/hr and Price $/hr are required.'],
    } as ScenarioEntry;
    expect(formatScenarioMetric(entry, 'cost', () => 'x')).toBe('—');
  });
});