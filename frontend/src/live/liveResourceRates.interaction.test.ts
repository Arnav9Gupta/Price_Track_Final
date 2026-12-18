import { describe, expect, it } from 'vitest';
import type { AppDatabase, ResourceRow } from '../domain/types';
import { calcRow } from '../domain/calc';
import { effectiveCostPrice } from './resourceTableColumns';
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

  it('accepts table-visible prototype rates when pricing master is configured but has no row', () => {
    const row: ResourceRow = {
      id: 'draft-clone',
      cat: 'Data Engineering',
      role: 'Lead Analyst',
      exp: '3-5 yrs',
      ppl: '3',
      mo: '6',
      bill: '100',
      covered: 'No',
      notes: '',
    };
    const db = { cases: [], users: [], costMasterConfigured: true, costMaster: {} } as AppDatabase;
    const displayed = effectiveCostPrice(calcRow('Onshore', row, db));
    expect(displayed.cost).toBe(80);
    expect(displayed.price).toBe(156);
    expect(validateResourceRates(row, 'Onshore', db)).toBeNull();
    const body = rowToCreatePayload(row, 'Onshore', db);
    expect(body.effective_cost_rate).toBe('80');
    expect(body.effective_price_rate).toBe('156');
  });

  it('serializes decimal manual overrides matching validation', () => {
    const row: ResourceRow = {
      id: 'n',
      cat: 'Analytics',
      role: 'Analyst',
      exp: '3-5 yrs',
      ppl: '1',
      mo: '1',
      bill: '100',
      covered: 'No',
      notes: '',
      demoRateOverride: true,
      demoRateInputs: { cost: 26.5, price: 55.65 },
      rateSnapshot: { cost: 26.5, price: 55.65 },
    };
    const db = { cases: [], users: [], costMasterConfigured: true, costMaster: {} } as AppDatabase;
    expect(validateResourceRates(row, 'Onshore', db)).toBeNull();
    const body = rowToCreatePayload(row, 'Onshore', db);
    expect(body.effective_cost_rate).toBe('26.5');
    expect(body.effective_price_rate).toBe('55.65');
  });

  it('blocks save payload when classification is incomplete (no displayable rates)', () => {
    const row: ResourceRow = {
      id: 'new',
      cat: 'Data Engineering',
      role: 'Lead Analyst',
      exp: '',
      ppl: '3',
      mo: '3',
      bill: '100',
      covered: 'No',
      notes: '',
    };
    const db = { cases: [], users: [], costMasterConfigured: true, costMaster: {} } as AppDatabase;
    expect(validateResourceRates(row, 'Onshore', db)).toMatch(/Cost \$\/hr and Price \$\/hr are required/);
    expect(validateResourceRow(row, 'Onshore')).toMatch(/Experience/);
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