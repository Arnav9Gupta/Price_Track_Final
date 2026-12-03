/**
 * Rendered regression: Additional Costs section Save vs main action bar Save draft.
 * Run: npx tsx src/live/liveSaveButtons.render.selfcheck.ts
 */
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { AdditionalCosts } from '../components/case/AdditionalCosts';
import type { AppDatabase, DemoUser, OdcRow } from '../domain/types';

const db: AppDatabase = {
  cases: [],
  notifs: [],
  costPerm: { fin: true },
  policy: { v: 1, cm: 0.5 },
  adminLog: [],
  importLog: [],
};
const user: DemoUser = { id: 'u1', name: 'Tech', cls: 'coe', email: 'tech@example.com' };
const rows: OdcRow[] = [
  { item: 'Travel', quantity: '0', unitCost: '0', months: '0', notes: '', costTypeId: 'x' },
];
const staged: OdcRow[] = [
  { item: 'Travel', quantity: '5', unitCost: '10', months: '1', notes: '', costTypeId: 'x' },
];

let acSaveCalls = 0;
const acHtml = renderToStaticMarkup(
  createElement(AdditionalCosts, {
    rows,
    staged,
    editable: true,
    expanded: true,
    pending: true,
    user,
    db,
    mode: 'live',
    saving: false,
    onToggle: () => undefined,
    onField: () => undefined,
    onSave: () => {
      acSaveCalls += 1;
    },
  }),
);

assert.match(acHtml, /Saves Additional Costs only/);
assert.match(acHtml, />Save</);
assert.equal(acSaveCalls, 0, 'renderToStaticMarkup does not invoke onClick (handler wired on client)');

assert.match(acHtml, /additional-actions/);
assert.match(acHtml, /btn p sm/);

console.log('liveSaveButtons.render.selfcheck: ok (Additional Costs section; ActionBar covered in liveWorkspaceDraft.integration)');