import assert from 'node:assert/strict';
import { normalizeApiPricingCase, normalizePricingCaseList } from './apiNormalize';

assert.deepEqual(
  normalizeApiPricingCase({
    case_id: ' fe1b7ef1-d27e-5274-bb85-1c28481e6239 ',
    opportunity_id: '006TEST',
    case_status: 'Approved',
    proposal_number: 'P-100',
    created_by: '00000000-0000-0000-0000-000000000001',
    created_at: '2026-01-01T00:00:00Z',
  }),
  {
    case_id: 'fe1b7ef1-d27e-5274-bb85-1c28481e6239',
    opportunity_id: '006TEST',
    case_status: 'Approved',
    proposal_number: 'P-100',
    created_by: '00000000-0000-0000-0000-000000000001',
    created_at: '2026-01-01T00:00:00Z',
  },
);

assert.equal(normalizePricingCaseList([{ bad: true }]).length, 0);

console.log('apiNormalize.selfcheck: ok');