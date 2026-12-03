/**
 * Render smoke test for RenewalWorkspace (Node + react-dom/server).
 * Run: npx tsx src/live/liveRenewalWorkspace.render.selfcheck.ts
 */
import { strict as assert } from 'assert';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { RenewalWorkspace } from '../components/case/RenewalWorkspace';
import type { PricingCase } from '../domain/types';

const c: PricingCase = {
  id: 'c1',
  opp: 'Renewal Opp',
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
  src: 100000,
  status: 'Draft',
  oppType: 'Renewal',
  region: 'US',
  vs: [
    {
      n: 1,
      state: 'Working Draft',
      on: [],
      off: [],
      bench: 0,
      by: 'API',
      ts: new Date().toISOString(),
      savedSig: null,
      savedRes: null,
      mandatoryCola: true,
      colaSnapshot: { pct: 5, region: 'US' },
    },
  ],
  ev: [],
  quote: null,
  route: null,
};

const html = renderToStaticMarkup(
  createElement(RenewalWorkspace, {
    c,
    v: c.vs[0],
    user: { id: 'u1', name: 'Tech', cls: 'coe', email: 'tech@example.com' },
    db: { cases: [c], notifs: [], costPerm: {}, policy: { v: 1, cm: 0.5 }, adminLog: [], importLog: [] },
    work: { on: [], off: [], bench: 0, odc: [], legacyODC: false, legacyAdditionalCost: 0 },
    editable: false,
    uiUid: 'ui',
    persist: () => undefined,
    onColaNote: () => undefined,
    onToast: () => undefined,
    mode: 'live',
    renewalApi: {
      master_cola_pct: 7,
      version_cola_pct: 5,
      mandatory_cola: true,
      client_partner_review: 'Pending',
    },
  }),
);
assert.ok(html.includes('Regional COLA'), 'expected Regional COLA section');
assert.ok(html.includes('5'), 'expected version snapshot pct in markup');
console.log('liveRenewalWorkspace.render.selfcheck ok');