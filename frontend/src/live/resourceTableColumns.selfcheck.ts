/** Offshore column order vs Onshore — run: npx tsx src/live/resourceTableColumns.selfcheck.ts */
import assert from 'node:assert/strict';
import { COLS } from '../domain/constants';
import { columnRateKind } from './resourceTableColumns';

const on = COLS.Onshore.map((c) => c[0]);
const off = COLS.Offshore.map((c) => c[0]);
assert.notDeepEqual(on, off);
assert.equal(columnRateKind('Onshore', 'c1'), 'cost');
assert.equal(columnRateKind('Onshore', 'rph'), 'price');
assert.equal(columnRateKind('Offshore', 'rph'), 'cost');
assert.equal(columnRateKind('Offshore', 'c1'), 'price');

const tcOn = on.indexOf('tc');
const trOn = on.indexOf('tr');
const tcOff = off.indexOf('tc');
const trOff = off.indexOf('tr');
assert.equal(tcOn, on.length - 3);
assert.equal(trOn, on.length - 2);
assert.equal(tcOff, off.length - 3);
assert.equal(trOff, off.length - 2);

console.log('resourceTableColumns.selfcheck: ok');