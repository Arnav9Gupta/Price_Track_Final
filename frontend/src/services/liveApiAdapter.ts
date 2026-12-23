import {
  activePersonaFromSessionBody,
  normalizePersonaEmail,
  parsePersonaSwitchResponse,
  parseSessionResponse,
} from '../live/livePersonaAuth';
import { liveSubmitDiag } from '../live/liveSubmitDiagnostics';

/**
 * FastAPI live-mode adapter (preserved from legacy frontend/app.js).
 * Not used in Preview Mode. Live UI imports this module only when __LIVE_MODE__ is true.
 *
 * All paths are relative to the Vite dev server (`npm run dev:live`) so auth cookies,
 * SameSite=strict, and CSRF stay same-origin; Vite proxies to loopback FastAPI without
 * rewriting Origin (see vite.config.ts).
 */

export type LiveState = {
  authenticated: boolean;
  csrf: string | null;
  cases: unknown[];
  opportunities: unknown[];
  detail: Record<string, unknown> | null;
  loading: boolean;
  error: string;
};

export const liveState: LiveState = {
  authenticated: false,
  csrf: null,
  cases: [],
  opportunities: [],
  detail: null,
  loading: false,
  error: '',
};

export class LiveApiError extends Error {
  status: number;
  /** FastAPI `detail` payload when JSON (e.g. duplicate scenario conflict). */
  detail: unknown;
  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
    this.name = 'LiveApiError';
  }
}

function newRequestCorrelationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}`;
}

function emitLiveFetchTrace(
  correlationId: string,
  method: string,
  resolvedUrl: string,
  status?: number,
  error?: string,
): void {
  const isDev = typeof import.meta !== 'undefined' && Boolean(import.meta.env?.DEV);
  if (!isDev || !__LIVE_MODE__) return;
  const payload = {
    sessionId: '59d6e5',
    timestamp: Date.now(),
    location: 'liveApiAdapter.ts',
    message: status !== undefined ? 'live_api_response' : 'live_api_dispatch',
    hypothesisId: 'D',
    data: { correlationId, method, resolvedUrl, status, error },
  };
  if (isDev) {
    console.info('[live-api]', payload.message, payload.data);
  }
}

export async function api(path: string, options: RequestInit = {}): Promise<unknown> {
  const method = (options.method || 'GET').toUpperCase();
  const correlationId = newRequestCorrelationId();
  const resolvedUrl =
    typeof window !== 'undefined' && window.location?.origin
      ? new URL(path, window.location.origin).href
      : path;
  emitLiveFetchTrace(correlationId, method, resolvedUrl);
  const response = await fetch(path, {
    ...options,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'X-Request-ID': correlationId,
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(liveState.csrf && method !== 'GET' ? { 'X-CSRF-Token': liveState.csrf } : {}),
      ...options.headers,
    },
  });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  const responseCorrelation = response.headers.get('X-Request-ID') ?? correlationId;
  emitLiveFetchTrace(responseCorrelation, method, resolvedUrl, response.status);
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') {
      liveState.authenticated = false;
      liveState.csrf = null;
    }
    const detail = (body as { detail?: unknown })?.detail;
    const message =
      typeof detail === 'string' ? detail : JSON.stringify(detail || body || `HTTP ${response.status}`);
    emitLiveFetchTrace(responseCorrelation, method, resolvedUrl, response.status, message.slice(0, 160));
    throw new LiveApiError(response.status, message, detail);
  }
  return body;
}

export async function login(email: string, password: string): Promise<void> {
  await api('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
  const session = (await api('/auth/session')) as { csrf_token: string };
  liveState.csrf = session.csrf_token;
  liveState.authenticated = true;
}

export async function logout(): Promise<void> {
  await api('/auth/logout', { method: 'POST' });
  liveState.csrf = null;
  liveState.authenticated = false;
}

export type PersonaSwitchResult = {
  /** Active development persona email (authorization subject), lowercased by API. */
  email: string;
  /** Active persona user id (`sub` in session claims). */
  user_id: string;
  /** Original signed-in actor (`actor_sub`); unchanged across persona switches. */
  actor_user_id?: string;
};

export async function switchDevPersona(email: string): Promise<PersonaSwitchResult> {
  const normalized = normalizePersonaEmail(email);
  const raw = await api('/auth/persona', {
    method: 'POST',
    body: JSON.stringify({ email: normalized }),
  });
  const parsed = parsePersonaSwitchResponse(raw);
  const session = await fetchSession();
  return {
    ...parsed,
    actor_user_id: parsed.actor_user_id ?? session.actor_user_id,
  };
}

export type LiveSessionInfo = {
  csrf_token: string;
  /** Active development persona email (`claims.email`). */
  email?: string;
  /** Active persona id (`claims.sub`). */
  user_id?: string;
  /** Login actor id (`claims.actor_sub` when persona switching; else same as sub). */
  actor_user_id?: string;
  expires_at?: number;
  /** Supplemental pricing:financial:view grant (dbo.user_roles financial_view). */
  financial_permission?: boolean;
};

/** Resolve active persona from session; ignores actor fields. */
export function activePersonaFromSession(session: LiveSessionInfo): { email: string; user_id: string } | null {
  return activePersonaFromSessionBody(session);
}

export async function fetchSession(): Promise<LiveSessionInfo> {
  const raw = await api('/auth/session');
  const session = parseSessionResponse(raw);
  liveState.csrf = session.csrf_token;
  liveState.authenticated = true;
  return session;
}

export async function loadPricingCases(): Promise<unknown[]> {
  return (await api('/pricing-cases?limit=100')) as unknown[];
}

export async function loadOpportunities(): Promise<unknown[]> {
  return (await api('/opportunities?limit=100')) as unknown[];
}

export async function loadPricingCasesDashboardContext(): Promise<unknown[]> {
  return (await api('/pricing-cases/dashboard-context?limit=100')) as unknown[];
}

export async function loadPricingCasesLiveSummary(): Promise<unknown[]> {
  return (await api('/pricing-cases/live-summary?limit=100')) as unknown[];
}

export async function loadOpportunitiesForPricingCases(): Promise<unknown[]> {
  return (await api('/opportunities/for-pricing-cases?limit=100')) as unknown[];
}

export async function fetchApprovedQuotes(caseId: string) {
  return api(`/pricing-cases/${caseId}/approved-quotes`);
}

export async function fetchPricingCase(caseId: string) {
  return api(`/pricing-cases/${encodeURIComponent(caseId)}`);
}

export async function fetchOpportunity(opportunityId: string) {
  return api(`/opportunities/${encodeURIComponent(opportunityId)}`);
}

export async function fetchDraftRevision(caseId: string) {
  return api(`/pricing-cases/${caseId}/draft/revision`);
}

export async function saveDraftRevision(
  caseId: string,
  expectedRevision: string,
  extras?: { bench_loading_pct?: string | null },
) {
  const body: Record<string, unknown> = { expected_revision: expectedRevision };
  if (extras?.bench_loading_pct != null && extras.bench_loading_pct !== '') {
    body.bench_loading_pct = extras.bench_loading_pct;
  }
  return api(`/pricing-cases/${caseId}/draft/save`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export async function postDraftReopen(caseId: string) {
  return api(`/pricing-cases/${caseId}/draft/reopen`, { method: 'POST' });
}

export async function postCreatePricingRevision(caseId: string, sourceVersionNumber: number) {
  return api(`/pricing-cases/${caseId}/draft/create-revision`, {
    method: 'POST',
    body: JSON.stringify({ source_version_number: sourceVersionNumber }),
  });
}

export async function fetchCaseEvents(caseId: string) {
  return api(`/pricing-cases/${caseId}/case-events`);
}

export async function fetchResources(caseId: string, deliverySide: 'Onshore' | 'Offshore') {
  const q = deliverySide ? `?delivery_side=${encodeURIComponent(deliverySide)}` : '';
  return api(`/pricing-cases/${caseId}/draft/resources${q}`);
}

export async function fetchMasterCostRate(
  caseId: string,
  params: {
    delivery_side: 'Onshore' | 'Offshore';
    category_snapshot: string;
    role_ref: string;
    experience_snapshot: string;
  },
) {
  const q = new URLSearchParams({
    delivery_side: params.delivery_side,
    category_snapshot: params.category_snapshot,
    role_ref: params.role_ref,
    experience_snapshot: params.experience_snapshot,
  });
  return api(`/pricing-cases/${caseId}/draft/resources/master-cost-rate?${q}`);
}

export function liveApiErrorMessage(error: unknown): string {
  if (error instanceof LiveApiError) {
    if (error.status === 401) return 'Session expired — sign in again';
    if (error.status === 403) return 'Resource access denied';
    if (error.status === 404) return 'Resource or working draft not found';
    if (error.status === 409) return error.message || 'Draft conflict or non-editable state';
    if (error.status === 422)
      return `Validation failed: ${error.message}`;
    if (error.status >= 500) {
      const isDev = typeof import.meta !== 'undefined' && Boolean(import.meta.env?.DEV);
      if (isDev) {
        const structured = error.detail;
        if (structured && typeof structured === 'object' && !Array.isArray(structured)) {
          const phase = (structured as { phase?: string }).phase;
          const sqlErr = (structured as { sql_error?: { exc_type?: string; native_error?: number } })
            .sql_error;
          const parts = [
            (structured as { message?: string }).message || error.message,
            phase ? `phase=${phase}` : '',
            sqlErr?.exc_type ? `sql=${sqlErr.exc_type}` : '',
            sqlErr?.native_error != null ? `err=${sqlErr.native_error}` : '',
          ].filter(Boolean);
          const brief = parts.join(' · ');
          return `Server error (${error.status}): ${brief.length > 200 ? `${brief.slice(0, 200)}…` : brief}`;
        }
        const brief =
          error.message.length > 160 ? `${error.message.slice(0, 160)}…` : error.message;
        return `Server error (${error.status}): ${brief}`;
      }
      return 'Backend or database unavailable';
    }
    return error.message;
  }
  return formatApiError(error);
}

export async function createResource(caseId: string, body: Record<string, unknown>) {
  return api(`/pricing-cases/${caseId}/draft/resources`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export async function patchResource(caseId: string, resourceId: string, body: Record<string, unknown>) {
  return api(`/pricing-cases/${caseId}/draft/resources/${resourceId}`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  });
}

export async function deleteResource(caseId: string, resourceId: string) {
  return api(`/pricing-cases/${caseId}/draft/resources/${resourceId}`, { method: 'DELETE' });
}

export async function fetchAdditionalCosts(caseId: string) {
  return api(`/pricing-cases/${caseId}/draft/additional-costs`);
}

export type AdditionalCostsSaveResponse = {
  draft_id: string;
  current_revision: string;
  saved_cost_types: string[];
};

export async function putAdditionalCosts(
  caseId: string,
  body: import('../live/liveAdditionalCostPayload').AdditionalCostsPutBody,
): Promise<AdditionalCostsSaveResponse> {
  return api(`/pricing-cases/${caseId}/draft/additional-costs`, {
    method: 'PUT',
    body: JSON.stringify(body),
  }) as Promise<AdditionalCostsSaveResponse>;
}

export async function fetchFinancialSummary(caseId: string) {
  return api(`/pricing-cases/${caseId}/draft/financial-summary`);
}

export async function postFinancialCalculate(
  caseId: string,
  body: Record<string, unknown>,
): Promise<import('../live/apiTypes').ApiFinancialPreview> {
  return api(`/pricing-cases/${caseId}/draft/financial-calculate`, {
    method: 'POST',
    body: JSON.stringify(body),
  }) as Promise<import('../live/apiTypes').ApiFinancialPreview>;
}

export async function fetchVersions(caseId: string) {
  return api(`/pricing-cases/${caseId}/versions`);
}

export async function fetchVersionSnapshot(caseId: string, versionNumber: number) {
  return api(`/pricing-cases/${caseId}/versions/${versionNumber}/snapshot`);
}

export async function fetchVersionColaSnapshots(caseId: string) {
  return api(`/pricing-cases/${caseId}/versions/cola-snapshots`);
}

export async function fetchRenewalReview(caseId: string) {
  return api(`/pricing-cases/${caseId}/renewal-review`);
}

export async function postRenewalMarkReviewed(caseId: string) {
  return api(`/pricing-cases/${caseId}/renewal-review/mark-reviewed`, { method: 'POST' });
}

export async function postRenewalEvaluateAlerts(caseId: string) {
  return api(`/pricing-cases/${caseId}/renewal-review/evaluate-alerts`, { method: 'POST' });
}

export async function postRenewalEnsureCola(caseId: string) {
  return api(`/pricing-cases/${caseId}/renewal-review/ensure-cola`, { method: 'POST' });
}

export async function fetchApprovalReadiness(caseId: string) {
  return api(`/pricing-cases/${caseId}/approvals/readiness`);
}

export async function fetchApprovalHistory(caseId: string) {
  return api(`/pricing-cases/${caseId}/approvals/history`);
}

export async function fetchApprovalSubmitPreview(caseId: string) {
  const path = `/pricing-cases/${caseId}/approvals/submit-preview`;
  liveSubmitDiag('dispatch submit-preview', { method: 'GET', path, caseId });
  try {
    const body = await api(path);
    liveSubmitDiag('submit-preview response', {
      ready: (body as { ready?: boolean } | null)?.ready,
      blockerCount: Array.isArray((body as { blockers?: unknown[] })?.blockers)
        ? (body as { blockers: unknown[] }).blockers.length
        : 0,
    });
    return body;
  } catch (error) {
    liveSubmitDiag('submit-preview failed', {
      status: error instanceof LiveApiError ? error.status : 'unknown',
      type: error instanceof Error ? error.name : typeof error,
    });
    throw error;
  }
}

export async function fetchApprovalForVersion(caseId: string, versionNumber: number) {
  return api(`/pricing-cases/${caseId}/approvals/versions/${versionNumber}`);
}

export async function fetchApprovalDetail(caseId: string, requestId: string) {
  return api(`/pricing-cases/${caseId}/approvals/${encodeURIComponent(requestId)}`);
}

export async function fetchApprovalPending(caseId: string) {
  return api(`/pricing-cases/${caseId}/approvals/pending`);
}

export async function postApprovalSubmit(caseId: string) {
  return api(`/pricing-cases/${caseId}/approvals/submit`, { method: 'POST' });
}

export async function postApprovalDecision(
  caseId: string,
  requestId: string,
  kind: 'approve' | 'request-changes' | 'reject',
  comments?: string,
) {
  const path =
    kind === 'approve'
      ? `/pricing-cases/${caseId}/approvals/${encodeURIComponent(requestId)}/approve`
      : kind === 'reject'
        ? `/pricing-cases/${caseId}/approvals/${encodeURIComponent(requestId)}/reject`
        : `/pricing-cases/${caseId}/approvals/${encodeURIComponent(requestId)}/request-changes`;
  return api(path, {
    method: 'POST',
    body: JSON.stringify(comments ? { comments } : {}),
  });
}

export async function fetchNotificationInbox() {
  return api('/notifications/inbox');
}

export async function postNotificationRead(notificationId: string) {
  return api(`/notifications/${encodeURIComponent(notificationId)}/read`, { method: 'POST' });
}

export async function fetchAgreementStatus(caseId: string, versionId: string) {
  return api(`/pricing-cases/${caseId}/versions/${versionId}/agreement/status`);
}

export async function listScenarios(caseId: string) {
  return api(`/pricing-cases/${caseId}/scenarios`);
}

export async function viewScenario(caseId: string, scenarioId: string) {
  return api(`/pricing-cases/${caseId}/scenarios/${encodeURIComponent(scenarioId)}`);
}

export async function createScenario(caseId: string, body: Record<string, unknown>) {
  return api(`/pricing-cases/${caseId}/scenarios`, { method: 'POST', body: JSON.stringify(body) });
}

export async function applyScenario(caseId: string, scenarioId: string, expectedRevision: string) {
  return api(`/pricing-cases/${caseId}/scenarios/${encodeURIComponent(scenarioId)}/apply`, {
    method: 'POST',
    body: JSON.stringify({ expected_revision: expectedRevision }),
  });
}

export async function deleteScenario(caseId: string, scenarioId: string, expectedRevision: string) {
  return api(`/pricing-cases/${caseId}/scenarios/${encodeURIComponent(scenarioId)}`, {
    method: 'DELETE',
    body: JSON.stringify({ expected_revision: expectedRevision }),
  });
}

export async function compareScenarios(caseId: string, left: string, right: string) {
  const q = new URLSearchParams({ left, right });
  return api(`/pricing-cases/${caseId}/scenarios/compare?${q.toString()}`);
}

export type HrEmployeeCostWorkspace = {
  schema_ok?: boolean;
  has_active_request?: boolean;
  can_edit?: boolean;
  request?: {
    request_id?: string;
    status?: string;
    proposal_number?: string;
    requested_by?: string;
    assigned_hr_spoc?: string;
    assigned_hr_user_id?: string;
    employees?: Record<string, unknown>[];
    hr_comments?: string;
  } | null;
  summary?: { requested_employees: number; details_provided: number; pending_details: number };
  history?: { request_id?: string; status?: string; updated_at?: string; submitted_at?: string }[];
};

export async function fetchHrEmployeeCostWorkspace(caseId: string): Promise<HrEmployeeCostWorkspace> {
  return api(`/pricing-cases/${caseId}/hr-employee-cost`) as Promise<HrEmployeeCostWorkspace>;
}

export async function postHrEmployeeCostSaveDraft(
  caseId: string,
  body: { employees: unknown[]; hr_comments?: string; documents?: unknown[] },
) {
  return api(`/pricing-cases/${caseId}/hr-employee-cost/save-draft`, { method: 'POST', body: JSON.stringify(body) });
}

export async function postHrEmployeeCostSubmit(
  caseId: string,
  body: { employees: unknown[]; hr_comments?: string; documents?: unknown[] },
) {
  return api(`/pricing-cases/${caseId}/hr-employee-cost/submit`, { method: 'POST', body: JSON.stringify(body) });
}

export function formatApiError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}