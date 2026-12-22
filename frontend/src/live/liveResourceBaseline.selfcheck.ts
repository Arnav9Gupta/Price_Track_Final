/** Offline — run: npx tsx src/live/liveResourceBaseline.selfcheck.ts */
import assert from 'node:assert/strict';
import {
  benchAssumptionDirty,
  captureBenchBaseline,
  captureResourceBaseline,
  resourcesDirty,
} from './liveResourceBaseline';
import type { WorkCopy } from '../domain/types';

const base: WorkCopy = {
  on: [{ id: '1', cat: 'A', role: 'R', exp: '3-5 yrs', ppl: '1', mo: '1', bill: '100', covered: 'No', notes: '' }],
  off: [],
  bench: 0,
  odc: [],
  legacyODC: false,
  legacyAdditionalCost: 0,
};

const sig = captureResourceBaseline(base);
const odcOnly: WorkCopy = {
  ...base,
  odc: [{ item: 'Travel', quantity: '1', unitCost: '1', months: '1', notes: '', costTypeId: 'x' }],
};
assert.equal(resourcesDirty(odcOnly, sig), false, 'ODC-only edits must not mark resources dirty');

const benchBaseline = captureBenchBaseline(base);
assert.equal(benchAssumptionDirty({ ...base, bench: 0.5 }, benchBaseline), true);
assert.equal(resourcesDirty({ ...base, bench: 0.5 }, sig), false, 'bench-only must not mark resource rows dirty');

console.log('liveResourceBaseline.selfcheck: ok');