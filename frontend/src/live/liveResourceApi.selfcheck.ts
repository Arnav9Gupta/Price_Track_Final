/**
 * Mocked fetch checks for resource write adapter — run: npx tsx src/live/liveResourceApi.selfcheck.ts
 */
import assert from 'node:assert/strict';
import {
  createResource,
  deleteResource,
  LiveApiError,
  liveState,
  patchResource,
} from '../services/liveApiAdapter';

const CASE_ID = 'fe1b7ef1-d27e-5274-bb85-1c28481e6239';
const RESOURCE_ID = '11111111-1111-4111-8111-111111111111';

type Call = { url: string; init?: RequestInit };
const calls: Call[] = [];

const originalFetch = globalThis.fetch;
globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
  const url = String(input);
  calls.push({ url, init });
  const method = (init?.method || 'GET').toUpperCase();
  if (url.includes('/draft/resources') && method === 'POST') {
    const parsed = init?.body ? JSON.parse(String(init.body)) : {};
    if (!parsed.role_ref) {
      return new Response(JSON.stringify({ detail: 'bad input' }), { status: 422 });
    }
    return new Response(JSON.stringify({ draft_resource_id: RESOURCE_ID }), { status: 201 });
  }
  if (url.includes(`/draft/resources/${RESOURCE_ID}`) && method === 'PATCH') {
    return new Response(JSON.stringify({ draft_resource_id: RESOURCE_ID, role_ref: 'Updated' }), { status: 200 });
  }
  if (url.includes(`/draft/resources/${RESOURCE_ID}`) && method === 'DELETE') {
    return new Response(null, { status: 204 });
  }
  if (url.includes('/draft/resources') && method === 'POST' && url.includes('invalid')) {
    return new Response(JSON.stringify({ detail: 'bad input' }), { status: 422 });
  }
  if (method === 'DELETE') {
    return new Response(JSON.stringify({ detail: 'locked' }), { status: 409 });
  }
  return new Response(JSON.stringify({ detail: 'unexpected' }), { status: 500 });
};

liveState.csrf = 'csrf-test-token';

try {
  const body = {
    delivery_side: 'Onshore',
    role_ref: 'Fictional Data Science',
    people: '1',
    months: '3',
    billability_pct: '1',
    unused_capacity_covered: false,
  };
  await createResource(CASE_ID, body);
  await patchResource(CASE_ID, RESOURCE_ID, body);
  await deleteResource(CASE_ID, RESOURCE_ID);

  assert.ok(calls.some((c) => c.url.endsWith(`/pricing-cases/${CASE_ID}/draft/resources`) && c.init?.method === 'POST'));
  assert.ok(
    calls.some((c) => c.url.endsWith(`/pricing-cases/${CASE_ID}/draft/resources/${RESOURCE_ID}`) && c.init?.method === 'PATCH'),
  );
  assert.ok(
    calls.some((c) => c.url.endsWith(`/pricing-cases/${CASE_ID}/draft/resources/${RESOURCE_ID}`) && c.init?.method === 'DELETE'),
  );
  const mutating = calls.filter((c) => c.init?.method && c.init.method !== 'GET');
  assert.ok(mutating.every((c) => (c.init?.headers as Record<string, string>)?.['X-CSRF-Token'] === 'csrf-test-token'));

  let got422 = false;
  try {
    await createResource(CASE_ID, { delivery_side: 'Onshore', people: '1', months: '1', billability_pct: '1', unused_capacity_covered: false });
  } catch (e) {
    got422 = e instanceof LiveApiError && e.status === 422;
  }
  assert.equal(got422, true);

  let got409 = false;
  try {
    await deleteResource(CASE_ID, '22222222-2222-4222-8222-222222222222');
  } catch (e) {
    got409 = e instanceof LiveApiError && e.status === 409;
  }
  assert.equal(got409, true);

  console.log('liveResourceApi.selfcheck: ok');
} finally {
  globalThis.fetch = originalFetch;
}