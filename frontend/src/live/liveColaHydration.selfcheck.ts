import assert from 'node:assert/strict';
import { applyVersionColaHydration } from './liveColaHydration';
import type { PricingCase } from '../domain/types';

const base: PricingCase = {
  id: 'c1',
  opp: 'Opp',
  oppId: 'OID',
  prop: 'P',
  acc: 'A',
  bu: 'B',
  cap: 'C',
  model: 'M',
  cur: 'USD',
  stage: 'S',
  est: 'E',
  cp: 'CP',
  bur: 'BU',
  src: null,
  status: 'Draft',
  oppType: 'Renewal',
  region: 'US',
  vs: [
    { n: 1, state: 'Approved', on: [], off: [], bench: 0, by: 'x', ts: '', savedSig: null, savedRes: null },
    { n: 2, state: 'Working Draft', on: [], off: [], bench: 0, by: 'x', ts: '', savedSig: null, savedRes: null },
  ],
  ev: [],
  quote: null,
  route: null,
};

const hydrated = applyVersionColaHydration(base, [
  { version_number: 1, cola_pct_display: 5, region_snapshot: 'US', cola_pct_invalid: false },
  { version_number: 2, cola_pct_display: 7, region_snapshot: 'US', cola_pct_invalid: false },
]);
assert.equal(hydrated.vs[0].colaSnapshot?.pct, 5);
assert.equal(hydrated.vs[1].colaSnapshot?.pct, 7);
console.log('liveColaHydration.selfcheck ok');