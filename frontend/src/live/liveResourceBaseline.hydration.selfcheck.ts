/**
 * Resource baseline on Additional Costs commit across lifecycle-shaped version lists.
 * Run: npx tsx src/live/liveResourceBaseline.hydration.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { AdditionalCosts } from '../components/case/AdditionalCosts';
import { captureResourceBaseline, preserveResourceBaselineOnOdcMerge, resourceBaselineUnset } from './liveResourceBaseline';
import type { WorkCopy } from '../domain/types';

const work: WorkCopy = {
  on: [{ id: '11111111-1111-4111-8111-111111111111', cat: 'Analytics', role: 'A', exp: '3-5 yrs', ppl: '1', mo: '6', bill: '100', covered: 'No', notes: '', demoRateInputs: { cost: 99, price: 149 } }],
  off: [],
  bench: 0,
  odc: [{ item: 'Travel', quantity: '0', unitCost: '0', months: '0', notes: '', costTypeId: 'x' }],
  legacyODC: false,
  legacyAdditionalCost: 0,
};

const committed: WorkCopy = {
  ...work,
  on: [{ ...work.on[0], demoRateInputs: { cost: 55, price: 105 } }],
};
const baseline = captureResourceBaseline(committed);
assert.equal(resourceBaselineUnset(work, null), true);
const merged = preserveResourceBaselineOnOdcMerge(work, baseline, [
  { item: 'Travel', quantity: '3', unitCost: '10', months: '1', notes: '', costTypeId: 'x' },
]);
assert.equal(merged.persistedResourceSig, baseline);
assert.equal(merged.dirty, true);
assert.equal(resourceBaselineUnset(merged.work, merged.persistedResourceSig), false);

const html = renderToStaticMarkup(
  createElement(AdditionalCosts, {
    rows: work.odc,
    staged: [{ item: 'Travel', quantity: '3', unitCost: '10', months: '1', notes: '', costTypeId: 'x' }],
    editable: true,
    expanded: true,
    pending: true,
    user: { id: 'u', name: 'Tech', cls: 'coe', email: 't@example.com' },
    db: { cases: [], notifs: [], costPerm: { fin: true }, policy: { v: 1, cm: 0.5 }, adminLog: [], importLog: [] },
    mode: 'live',
    saving: false,
    onToggle: () => undefined,
    onField: () => undefined,
    onSave: () => undefined,
  }),
);
assert.match(html, /Saves Additional Costs only/);

console.log('liveResourceBaseline.hydration.selfcheck: ok');