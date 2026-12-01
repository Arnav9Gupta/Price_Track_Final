/**
 * Offline live summary normalization — run: npx tsx src/live/liveSummary.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { TYPES } from '../domain/constants';
import { normalizeLiveSummaryList } from './apiNormalize';
import { mapDashboardCase, mapOpportunityIndex, normalizeOpportunityKey } from './liveMappers';

const payload = [
  {
    case: {
      case_id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
      opportunity_id: '006PT5A000000000011',
      proposal_number: 'PT5A-2026-0011',
      case_status: 'Approved',
      created_by: '00000000-0000-0000-0000-000000000001',
      created_at: '2026-11-24T00:00:00Z',
    },
    opportunity: {
      opportunity_id: '006PT5A000000000011',
      name: 'Fictional Expansion Opportunity 11',
      account_name: 'Fictional Account 04',
      order_value: '238000',
      stage: 'Negotiation',
      primary_capability: 'Fictional Cloud Delivery',
      region: 'Europe',
      opportunity_type: 'Expansion',
    },
    dashboard: {
      case_id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
      tech_coe_estimator: 'Price Track Demo User',
      client_partner: 'Priya Menon',
      bu_head: 'Neha Kapoor',
      latest_version_number: 1,
      latest_version_status: 'Working Draft',
    },
  },
];

const rows = normalizeLiveSummaryList(payload);
assert.equal(rows.length, 1);
const opps = mapOpportunityIndex(rows.map((r) => r.opportunity!).filter(Boolean));
const mapped = mapDashboardCase(
  rows[0].case,
  opps.get(normalizeOpportunityKey(rows[0].case.opportunity_id)),
  rows[0].dashboard,
);
assert.equal(mapped.opp, 'Fictional Expansion Opportunity 11');
assert.equal(mapped.acc, 'Fictional Account 04');
assert.equal(mapped.src, 238000);
assert.equal(mapped.cap, 'Fictional Cloud Delivery');
assert.equal(mapped.cp, 'Priya Menon');
assert.equal(mapped.bur, 'Neha Kapoor');
assert.equal(mapped.oppType, TYPES[1]);
assert.equal(mapped.sourceOpportunityType, 'Expansion');

console.log('liveSummary.selfcheck: ok');