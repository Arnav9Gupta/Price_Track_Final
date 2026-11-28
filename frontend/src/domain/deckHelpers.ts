import { lookup } from './calc';
import { T, clone } from './format';
import { TYPES } from './constants';
import { latest } from './permissions';
import { enrichRenewalCaseMetadata } from './renewalAlerts';
import { stampMandatoryCola } from './renewalCola';
import type { AppDatabase, PricingCase, Version } from './types';

export function typeChipIndex(oppType?: string) {
  const t = oppType || '';
  const i = TYPES.indexOf(t as (typeof TYPES)[number]);
  return i >= 0 ? i : 1;
}

export function typeChipClass(c: PricingCase) {
  return `bd type-chip type-${typeChipIndex(c.oppType)}`;
}

export function flowNames(c: PricingCase) {
  return c.oppType === TYPES[0]
    ? [
        'Salesforce tag',
        'Alert to Sales',
        'COLA applied',
        'Client Partner reviews',
        'Utilization check',
        'Price',
        'Negotiate',
        'Approval',
        'Agreed',
        'Won',
      ]
    : ['Request Pricing', 'Tech COE estimate', 'Rates', 'Price (V1)', 'Negotiate', 'Approval', 'Agreed', 'Won'];
}

export function flowIndex(c: PricingCase) {
  const ns = flowNames(c);
  const v = latest(c);
  if (c.stage === 'Closed Won (source)') return ns.length - 1;
  if (c.status === 'Agreed') return ns.length - 2;
  if (c.status === 'Approved' || c.status.includes('Approval') || c.status.includes('Escalated') || c.status.includes('Review'))
    return ns.length - 3;
  if (v.lifecycle === 'In negotiation') return ns.length - 4;
  if (v.lifecycle === 'Calculated') return ns.length - 5;
  if (c.status === 'Requested') return 0;
  if (['Rework Required', 'Revision Requested'].includes(c.status)) return c.oppType === TYPES[0] ? 3 : 1;
  if (v.state === 'Submitted') return ns.length - 3;
  return c.oppType === TYPES[0] ? 4 : 2;
}

export function waitingLabel(c: PricingCase) {
  const s = c.route?.steps.find((x) => !x.dec);
  return s ? `${s.role} (${s.who})` : 'no active reviewer';
}

export function stageAgeDays(c: PricingCase) {
  const since = c.stageSince || c.ev[0]?.ts || new Date().toISOString();
  return Math.max(1, Math.floor((Date.now() - Date.parse(since)) / 86400000));
}

export function isRenewal(c: PricingCase) {
  return c.oppType === 'Renewal' || c.type === 'Renewal';
}

export function enrichDeckDatabase(db: AppDatabase): AppDatabase {
  const regions = db.cola?.map((r) => r.region) || ['Americas', 'EMEA', 'India', 'US', 'LatAm'];
  db.cases.forEach((c, i) => {
    if (c.type === 'Renewal' || c.id === 'PC-111') {
      c.oppType = 'Renewal';
      c.type = 'Renewal';
    } else if (c.type === 'Revision') {
      c.oppType = TYPES[Math.floor(i / 4) % TYPES.length];
      if (c.oppType.startsWith('Renewal')) c.oppType = TYPES[1];
    } else {
      c.oppType = TYPES[Math.floor(i / 4) % TYPES.length];
      if (c.oppType.startsWith('Renewal')) c.oppType = TYPES[1];
    }
    if (c.type !== 'Renewal' && c.type !== 'Revision') c.type = c.type || 'New business';
    c.region = ['India', 'US', 'LatAm'][i % 3];
    c.stageSince = c.stageSince || T(24 * (1 + (i % 4)));
    c.hrStatus = c.hrStatus || 'Requested';
    c.actual = c.actual ?? (i % 2 ? 160 : 200);
    c.sow = c.sow ?? 160;
    if (c.oppType === TYPES[1]) c.clientRateCard = !['PC-105', 'PC-108'].includes(c.id);
    if (!c.expectedCloseDate) c.expectedCloseDate = '2026-12-31';
    if (!c.contractTerm) c.contractTerm = '12 months';

    const colaRow = db.cola?.find((x) =>
      c.region === 'India' ? x.region === 'Americas' : c.region === 'US' ? x.region === 'Americas' : x.region === 'EMEA',
    );

    for (const v of c.vs) {
      v.discount = v.discount ?? 0;
      v.colaSnapshot =
        c.type === 'Renewal'
          ? clone({
              pct: colaRow?.pct ?? null,
              region: c.region || undefined,
              effective: colaRow?.effective,
            })
          : null;
      let j = 0;
      for (const r of [...v.on, ...v.off]) {
        const side = v.on.includes(r) ? 'Onshore' : 'Offshore';
        r.location =
          j % 3 === 2
            ? 'Portugal'
            : c.region === 'India'
              ? 'Bangalore'
              : c.region === 'US'
                ? 'Delaware'
                : 'São Paulo';
        r.source =
          c.oppType === TYPES[2] ? 'C5i standard' : (['Client rate', 'C5i standard', 'HR cost'] as const)[j % 3];
        const m = lookup(side, r.cat, r.role, r.exp);
        r.rateSnapshot = m ? clone(m) : r.rateSnapshot;
        r.rateKey = [r.cat, r.role, r.exp].join('|');
        j++;
      }
    }

    if (c.oppType === TYPES[2] && c.id !== 'PC-110') {
      for (const v of c.vs) {
        for (const r of [...v.on, ...v.off]) {
          if (['Portugal', 'Delaware'].includes(r.location || '')) {
            r.location = c.region === 'India' ? 'Bangalore' : c.region === 'US' ? 'United States' : 'São Paulo';
          }
        }
      }
    }
    if (c.oppType === TYPES[2] && c.id === 'PC-110') {
      for (const v of c.vs) {
        for (const r of [...v.on, ...v.off]) {
          if (['Portugal', 'Delaware'].includes(r.location || '')) {
            r.missingLocation = true;
            r.source = 'HR cost';
            r.rateSnapshot = undefined;
          }
        }
      }
    }
    if (c.type !== 'Renewal') {
      c.vs.forEach((v) => {
        v.colaSnapshot = null;
      });
    }
    if (c.oppType === 'Renewal') c.oppType = 'Renewal';
  });

  db.policy.finance = db.policy.finance ?? 0.35;
  db.policy.ceo = db.policy.ceo ?? 0.25;
  db.costMaster = db.costMaster ?? {};
  for (const c of db.cases) {
    c.hrRequests = c.hrRequests ?? [];
    let i = 0;
    for (const v of c.vs) {
      v.gm = v.gm ?? (i % 2 === 0 ? 0.55 : 0.45);
      v.gmSource = v.gmSource ?? 'Synthetic GM reference (not calculated)';
      i++;
    }
    if (isRenewal(c)) {
      for (const v of c.vs) {
        stampMandatoryCola(db, c, v);
        v.renewal ??= {
          decision: v.state === 'Draft' ? 'pending' : 'applied',
          appliedPct: v.colaSnapshot?.pct ?? 0,
          review: v.state === 'Draft' ? 'Not requested' : v.mandatoryCola && v.colaSnapshot?.pct != null ? 'Reviewed' : 'Not requested',
        };
      }
    }
  }
  enrichRenewalCaseMetadata(db);
  return db;
}

export function initials(name: string) {
  return name
    .split(' ')
    .map((x) => x[0])
    .join('')
    .slice(0, 2);
}

export function compareResourceVersions(va: Version, vb: Version) {
  const diff: string[] = [];
  const sides: ['on', 'off'] = ['on', 'off'];
  for (const side of sides) {
    const a = va[side];
    const b = vb[side];
    if (a.length !== b.length) diff.push(`${side}: row count ${a.length} → ${b.length}`);
    const n = Math.max(a.length, b.length);
    for (let i = 0; i < n; i++) {
      const ra = a[i];
      const rb = b[i];
      if (!ra || !rb) continue;
      const keys = ['cat', 'role', 'exp', 'ppl', 'mo', 'bill'] as const;
      for (const k of keys) {
        if (String(ra[k]) !== String(rb[k])) diff.push(`${side} row ${i + 1}: ${k} ${ra[k]} → ${rb[k]}`);
      }
    }
  }
  return diff;
}