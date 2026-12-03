/**
 * Component-adjacent interaction checks (pure functions used by Live approval UI).
 * Run: npx tsx src/live/liveApprovalInteraction.test.ts
 */
import { buildApprovalRouteFromDetail, pendingRequestId, liveMyApprovalStep } from './liveApprovalRoute';
import { mapInboxNotifications } from './liveNotifications';
import { submitPreviewDialogHtml } from './liveApprovalSubmitDialog';
import { LiveApiError, liveApiErrorMessage } from '../services/liveApiAdapter';
import { applyApprovedQuotesToCase, resolveApprovedQuoteForView } from './liveApprovedQuote';
import type { PricingCase } from '../domain/types';
import { odcDefaults } from '../domain/odc';

function expect(cond: unknown, msg: string): asserts cond {
  if (!cond) throw new Error(msg);
}

function run() {
  const detail = {
    actionable: false,
    request: {
      approval_request_id: 'rid-1',
      status: 'Illustrative',
      route_snapshot: '{"revenue":"600000","gm":"0.45"}',
    },
    steps: [
      {
        step_id: 's1',
        reviewer_role_key: 'bu_head',
        reviewer_user_id: 'u-bu',
        reviewer_display_name: 'Neha Kapoor',
        sequence_number: 1,
        status: 'Pending',
      },
    ],
    decisions: [],
  };
  expect(pendingRequestId(detail) === null, 'Illustrative requests must not be actionable');

  const route = buildApprovalRouteFromDetail(detail, 1);
  expect(route != null, 'route built');
  expect(route!.steps[0].who === 'Neha Kapoor', 'reviewer display name');

  const actionable = { ...detail, actionable: true, request: { ...detail.request, status: 'Pending' } };
  expect(pendingRequestId(actionable) === 'rid-1', 'pending request id');
  const mine = liveMyApprovalStep(actionable, 'u-bu');
  expect(mine?.role === 'BU' && mine.stepId === 's1', 'my step');
  expect(liveMyApprovalStep(actionable, 'other-user') == null, 'not my step');

  const notifs = mapInboxNotifications(
    [
      {
        id: 'n1',
        case_id: 'c1',
        version_id: 'v1',
        title: 'Awaiting Sales Lead Approval',
        body: 'PC-10: Awaiting Sales Lead Approval',
        navigation_anchor: 'sec-rev',
        created_at: '2026-01-01T00:00:00Z',
        read_at: null,
      },
    ],
    'user-uuid',
  );
  expect(notifs.length === 1 && !notifs[0].read && notifs[0].anchor === 'sec-rev', 'inbox map');

  const html = submitPreviewDialogHtml(
    { opp: 'Opp', prop: 'P-1', displayId: 'PC-10' },
    {
      ready: true,
      opportunity_amount: '600000',
      actual_overall_gm_pct: '0.45',
      route: { sequence: [{ role: 'bu_head' }, { role: 'sales_lead' }, { role: 'evp' }] },
    },
  );
  expect(html.includes('BU Head → Sales Lead → EVP'), 'submit preview route');

  const base: PricingCase = {
    id: 'c1',
    opp: 'Opp',
    oppId: 'o1',
    prop: 'P-1',
    acc: '—',
    bu: '—',
    cap: '—',
    model: '—',
    cur: 'USD',
    stage: '—',
    est: '—',
    cp: '—',
    bur: '—',
    src: 100,
    status: 'Approved',
    vs: [
      { n: 1, state: 'Approved', on: [], off: [], bench: 0, by: '—', ts: '', savedSig: null, savedRes: null, odc: odcDefaults() },
      { n: 2, state: 'Working Draft', on: [], off: [], bench: 0, by: '—', ts: '', savedSig: null, savedRes: null, odc: odcDefaults() },
    ],
    ev: [],
    quote: null,
    route: null,
  };
  const hydrated = applyApprovedQuotesToCase(base, {
    latest_total_revenue: '500000',
    by_version_number: { '1': '500000' },
    source: 'version_financial_result',
  });
  expect(hydrated.quote === 500_000 && hydrated.vs[0].savedRes?.rev === 500_000, 'approved quote hydration');
  const histView = resolveApprovedQuoteForView(
    hydrated,
    1,
    { provisional_total_revenue: '500000' },
    { latest_total_revenue: '600000', by_version_number: { '1': '500000' } },
  );
  expect(histView === 500_000, 'historical approved quote unchanged by latest draft');

  expect(liveApiErrorMessage(new LiveApiError(409, 'stale')) === 'stale', '409 passthrough');
  expect(liveApiErrorMessage(new LiveApiError(500, 'Internal server error')).length > 0, '500 message');

  console.log('liveApprovalInteraction.test.ts: all passed');
}

run();