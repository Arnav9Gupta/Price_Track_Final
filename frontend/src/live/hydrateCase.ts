import type { PricingCase } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import { normalizeApiOpportunity, normalizeApiPricingCase } from './apiNormalize';
import {
  fetchAdditionalCosts,
  fetchAgreementStatus,
  fetchApprovedQuotes,
  fetchCaseEvents,
  fetchApprovalForVersion,
  fetchApprovalHistory,
  fetchApprovalReadiness,
  fetchFinancialSummary,
  fetchOpportunity,
  fetchPricingCase,
  fetchDraftRevision,
  fetchResources,
  fetchVersions,
  fetchVersionColaSnapshots,
  fetchRenewalReview,
  postRenewalEvaluateAlerts,
  postRenewalEnsureCola,
  LiveApiError,
} from '../services/liveApiAdapter';
import type {
  ApiAdditionalCost,
  ApiFinancialPreview,
  ApiOpportunity,
  ApiPricingCase,
  ApiPricingVersion,
} from './apiTypes';
import type { ApiVersionColaSnapshot } from './apiTypes';
import { applyVersionColaHydration } from './liveColaHydration';
import { applyRenewalReviewHydration } from './liveRenewalHydration';
import { latest } from '../domain/permissions';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import { numOrNull } from './liveRenewalReviewState';
import {
  enrichCaseFromWorkspace,
  mapAdditionalCosts,
  mapDashboardCase,
  mapResourceRow,
  normalizeOpportunityKey,
  parseResourceList,
} from './liveMappers';
import { resolveSavedCalculationForBundle } from './liveSavedCalculationSnapshot';
import { applyVersionApprovalView, type VersionApprovalDetail } from './liveApprovalByVersion';
import {
  resolveAuthoritativeLogicalWorkingVersion,
  resolveOpenVersionNumber,
  syncPricingCaseWorkingVersions,
} from './liveVersionLifecycle';
import { applyLiveApprovalState, approvalDetailFromVersionDetail, pendingRequestId } from './liveApprovalRoute';
import { applyApprovedQuotesToCase, type ApprovedQuotesPayload } from './liveApprovedQuote';
import { benchApiFractionToUiPercent } from './liveBenchAssumptions';
import { parseCapturedHoursPerMonth } from './liveWorkingHours';
import { resolveHoursPerMonth } from '../domain/resourceUtilization';

function pickPendingApprovalDetail(
  details: Record<number, VersionApprovalDetail | null>,
): VersionApprovalDetail | null {
  const nums = Object.keys(details)
    .map((k) => Number(k))
    .filter((n) => Number.isFinite(n))
    .sort((a, b) => b - a);
  for (const n of nums) {
    const d = details[n];
    if (d?.request?.status === 'Pending') return d;
  }
  return null;
}

function pickApprovalDetailForOpenVersion(
  details: Record<number, VersionApprovalDetail | null>,
  openVersionN: number,
): VersionApprovalDetail | null {
  if (Object.prototype.hasOwnProperty.call(details, openVersionN)) {
    return details[openVersionN] ?? null;
  }
  const nums = Object.keys(details)
    .map((k) => Number(k))
    .filter((n) => Number.isFinite(n))
    .sort((a, b) => b - a);
  return nums.length ? details[nums[0]] ?? null : null;
}

async function safeOptional<T>(label: string, run: () => Promise<T>): Promise<T | null> {
  try {
    return await run();
  } catch {
    return null;
  }
}

export type HydratePricingCaseOptions = {
  preferredOpenVersion?: number | null;
  preserveWorkingVersion?: boolean;
  previousOpenVersion?: number | null;
};

export async function hydratePricingCase(
  caseId: string,
  oppIndex: Map<string, ApiOpportunity>,
  hydrateOpts?: HydratePricingCaseOptions,
): Promise<{ pricingCase: PricingCase; bundle: LiveCaseBundle }> {
  const headerRaw = await fetchPricingCase(caseId);
  const header = normalizeApiPricingCase(headerRaw);
  if (!header) {
    throw new Error('Case header from FastAPI is missing case_id or opportunity_id');
  }
  let opp = oppIndex.get(normalizeOpportunityKey(header.opportunity_id)) ?? null;
  if (!opp) {
    opp =
      normalizeApiOpportunity(
        await safeOptional('opportunity', () => fetchOpportunity(header.opportunity_id)),
      ) ?? null;
  }
  const base = mapDashboardCase(header, opp);

  let onRaw: unknown;
  let offRaw: unknown;
  try {
    [onRaw, offRaw] = await Promise.all([fetchResources(caseId, 'Onshore'), fetchResources(caseId, 'Offshore')]);
  } catch (e) {
    if (e instanceof LiveApiError && (e.status === 401 || e.status === 403)) {
      throw new Error(
        `${e.status === 401 ? 'Session expired' : 'Case access denied'} — cannot load draft resources. Sign in again or confirm Tech COE assignment.`,
      );
    }
    throw e;
  }

  const [
    costsRaw,
    financial,
    versionsRaw,
    versionColaRaw,
    draftRevision,
    readiness,
    history,
    approvedQuotesRaw,
    caseEventsRaw,
  ] = await Promise.all([
    safeOptional('additional costs', () => fetchAdditionalCosts(caseId)),
    safeOptional('financial summary', () => fetchFinancialSummary(caseId)),
    safeOptional('versions', () => fetchVersions(caseId)),
    safeOptional('version cola', () => fetchVersionColaSnapshots(caseId)),
    safeOptional('draft revision', () => fetchDraftRevision(caseId)),
    safeOptional('approval readiness', () => fetchApprovalReadiness(caseId)),
    safeOptional('approval history', () => fetchApprovalHistory(caseId)),
    safeOptional('approved quotes', () => fetchApprovedQuotes(caseId)),
    safeOptional('case events', () => fetchCaseEvents(caseId)),
  ]);

  const onApi = parseResourceList(onRaw);
  const offApi = parseResourceList(offRaw);
  const on = onApi.map(mapResourceRow);
  const off = offApi.map(mapResourceRow);
  const costsApi = Array.isArray(costsRaw) ? (costsRaw as ApiAdditionalCost[]) : [];
  const costs = mapAdditionalCosts(costsApi);
  const versions = Array.isArray(versionsRaw) ? (versionsRaw as ApiPricingVersion[]) : [];

  const fin = (financial ?? null) as ApiFinancialPreview | null;
  const draftEarly = draftRevision as {
    draft_status?: string;
    logical_working_version_number?: number | null;
    bench_loading_pct?: unknown;
  } | null;
  const benchUi = benchApiFractionToUiPercent(draftEarly?.bench_loading_pct);
  const caseEventsList = Array.isArray((caseEventsRaw as { events?: unknown[] } | null)?.events)
    ? ((caseEventsRaw as { events: unknown[] }).events as Record<string, unknown>[])
    : [];
  const draftStatusEarly = draftEarly?.draft_status ?? null;
  const backendLogicalEarly = draftEarly?.logical_working_version_number ?? null;
  let pricingCase = enrichCaseFromWorkspace(base, {
    on: onApi,
    off: offApi,
    costs: costsApi,
    versions,
    financial: fin,
    opp,
    draftStatus: draftStatusEarly,
    backendLogicalWorkingVersion: backendLogicalEarly,
    caseEvents: caseEventsList,
    benchLoadingPct: draftEarly?.bench_loading_pct,
  });
  pricingCase = syncPricingCaseWorkingVersions(pricingCase, {
    draftStatus: draftStatusEarly,
    backendLogicalWorkingVersion: backendLogicalEarly,
    caseEvents: caseEventsList,
    on,
    off,
    costs,
    bench: benchUi,
  });
  const colaBody = versionColaRaw as { snapshots?: ApiVersionColaSnapshot[] } | null;
  const snapshots = Array.isArray(colaBody?.snapshots) ? colaBody.snapshots : [];
  if (snapshots.length) {
    pricingCase = applyVersionColaHydration(pricingCase, snapshots);
  }

  let renewalReview: RenewalReviewApi | null =
    ((await safeOptional('renewal review', () => fetchRenewalReview(caseId))) as RenewalReviewApi | null) ??
    null;
  let snapMissing =
    renewalReview?.mandatory_cola === true &&
    numOrNull(renewalReview.version_cola_pct) == null &&
    renewalReview.client_partner_review !== 'Reviewed';
  if (snapMissing) {
    try {
      await postRenewalEnsureCola(caseId);
      renewalReview =
        ((await safeOptional('renewal review retry', () => fetchRenewalReview(caseId))) as
          | RenewalReviewApi
          | null) ?? renewalReview;
    } catch {
      /* explicit ensure failed — workspace remains read-only */
    }
  }
  if (renewalReview) {
    const targetN =
      renewalReview.version_number != null ? Number(renewalReview.version_number) : Number.NaN;
    const lv = Number.isFinite(targetN)
      ? pricingCase.vs.find((row) => row.n === targetN) ?? latest(pricingCase)
      : latest(pricingCase);
    if (lv) pricingCase = applyRenewalReviewHydration(pricingCase, lv, renewalReview);
    void postRenewalEvaluateAlerts(caseId).catch(() => undefined);
  }

  let agreementStatus: Record<string, unknown> | null = null;
  const topVersion = versions[0];
  if (topVersion?.version_id) {
    agreementStatus = (await safeOptional('agreement status', () =>
      fetchAgreementStatus(caseId, topVersion.version_id),
    )) as Record<string, unknown> | null;
  }

  const draft = draftRevision as {
    current_revision?: string;
    saved_revision?: string | null;
    draft_status?: string;
    resources_writable?: boolean;
    effective_rates_writable?: boolean;
    reopen_permitted?: boolean;
    reopen_block_reason?: string | null;
    draft_saved_at?: string | null;
    saved_calculation?: {
      saved_revision?: string | null;
      saved_at?: string | null;
      financial_preview?: Record<string, unknown> | null;
      available?: boolean;
      source?: string;
    } | null;
  } | null;

  const historyRows = Array.isArray(history) ? history : [];
  const draftIdentity = draft as {
    logical_working_version_number?: number | null;
    latest_captured_version_number?: number | null;
    latest_captured_version_status?: string | null;
  } | null;
  const logicalWorking = draftIdentity?.logical_working_version_number ?? null;
  const draftStatus = draft?.draft_status ?? null;
  pricingCase = syncPricingCaseWorkingVersions(pricingCase, {
    draftStatus,
    backendLogicalWorkingVersion: logicalWorking,
    caseEvents: caseEventsList,
    on,
    off,
    costs,
    bench: benchUi,
  });
  const authoritativeLogical = resolveAuthoritativeLogicalWorkingVersion({
    draftStatus,
    backendLogicalWorkingVersion: logicalWorking,
    caseEvents: caseEventsList,
    assembled: pricingCase.vs,
  });
  const openVersionN = resolveOpenVersionNumber({
    assembled: pricingCase.vs,
    draftStatus,
    logicalWorkingVersionNumber: authoritativeLogical,
    preferredVersion: hydrateOpts?.preferredOpenVersion,
    preserveWorkingVersion: hydrateOpts?.preserveWorkingVersion,
    previousOpenVersion: hydrateOpts?.preserveWorkingVersion
      ? hydrateOpts?.previousOpenVersion
      : null,
  });
  const capturedNums = [
    ...new Set(
      versions
        .map((row) => Number(row.version_number))
        .filter((n) => Number.isFinite(n) && n >= 1),
    ),
  ];
  const prefetchedApprovals = await Promise.all(
    capturedNums.map((n) =>
      safeOptional(`approval v${n}`, () => fetchApprovalForVersion(caseId, n)),
    ),
  );
  const approvalDetailsByVersion: Record<number, VersionApprovalDetail | null> = {};
  capturedNums.forEach((n, idx) => {
    approvalDetailsByVersion[n] = (prefetchedApprovals[idx] as VersionApprovalDetail | null) ?? null;
  });
  let versionApproval = approvalDetailsByVersion[openVersionN] ?? null;
  if (!Object.prototype.hasOwnProperty.call(approvalDetailsByVersion, openVersionN)) {
    versionApproval = (await safeOptional('approval for version', () =>
      fetchApprovalForVersion(caseId, openVersionN),
    )) as VersionApprovalDetail | null;
    approvalDetailsByVersion[openVersionN] = versionApproval;
  }
  for (const n of Object.keys(approvalDetailsByVersion)) {
    const num = Number(n);
    const detail = approvalDetailsByVersion[num];
    if (detail?.request) {
      pricingCase = applyVersionApprovalView(pricingCase, num, detail);
    }
  }
  const pendingDetail = pickPendingApprovalDetail(approvalDetailsByVersion);
  const pendingForState = approvalDetailFromVersionDetail(pendingDetail);
  if (pendingForState?.request?.status === 'Pending') {
    pricingCase = applyLiveApprovalState(pricingCase, versions, pendingForState);
  }
  const approvalDetail = (pendingDetail ??
    pickApprovalDetailForOpenVersion(approvalDetailsByVersion, openVersionN) ??
    versionApproval) as Record<string, unknown> | null;
  const approvedQuotes = (approvedQuotesRaw ?? null) as ApprovedQuotesPayload | null;
  pricingCase = applyApprovedQuotesToCase(pricingCase, approvedQuotes);
  pricingCase = syncPricingCaseWorkingVersions(pricingCase, {
    draftStatus,
    backendLogicalWorkingVersion: logicalWorking,
    caseEvents: caseEventsList,
    on,
    off,
    costs,
    bench: benchUi,
  });
  const finalLogical = resolveAuthoritativeLogicalWorkingVersion({
    draftStatus,
    backendLogicalWorkingVersion: logicalWorking,
    caseEvents: caseEventsList,
    assembled: pricingCase.vs,
  });
  const finalOpenVersionN = resolveOpenVersionNumber({
    assembled: pricingCase.vs,
    draftStatus,
    logicalWorkingVersionNumber: finalLogical,
    preferredVersion: hydrateOpts?.preferredOpenVersion,
    preserveWorkingVersion: hydrateOpts?.preserveWorkingVersion,
    previousOpenVersion: hydrateOpts?.preserveWorkingVersion
      ? (hydrateOpts?.previousOpenVersion ?? openVersionN)
      : null,
  });
  const savedCalc = resolveSavedCalculationForBundle(
    caseId,
    {
      saved_revision: draft?.saved_revision ?? null,
      draft_saved_at: draft?.draft_saved_at ?? null,
      current_revision: draft?.current_revision ?? null,
    },
    draft?.saved_calculation ?? null,
  );

  return {
    pricingCase,
    bundle: {
      draftRevision: draft?.current_revision ?? null,
      workingDraftId: (draft as { draft_id?: string } | null)?.draft_id ?? null,
      draftStatus: draft?.draft_status ?? null,
      resourcesWritable: typeof draft?.resources_writable === 'boolean' ? draft.resources_writable : null,
      effectiveRatesWritable:
        typeof draft?.effective_rates_writable === 'boolean' ? draft.effective_rates_writable : null,
      reopenPermitted: typeof draft?.reopen_permitted === 'boolean' ? draft.reopen_permitted : null,
      reopenBlockReason: draft?.reopen_block_reason ?? null,
      financial: fin as Record<string, unknown> | null,
      savedFinancial: savedCalc.savedFinancial,
      draftSavedAt: savedCalc.draftSavedAt,
      savedRevision: savedCalc.savedRevision,
      approvalReadiness: (readiness ?? null) as Record<string, unknown> | null,
      approvalHistory: historyRows,
      approvalDetail: approvalDetail as Record<string, unknown> | null,
      approvalDetailsByVersion: approvalDetailsByVersion as Record<string, unknown>,
      approvedQuotes: approvedQuotes as Record<string, unknown> | null,
      caseEvents: caseEventsList,
      openVersionNumber: finalOpenVersionN,
      activeWorkingVersionNumber:
        finalLogical != null && pricingCase.vs.some((v) => v.n === finalLogical)
          ? finalLogical
          : finalOpenVersionN,
      logicalWorkingVersionNumber: finalLogical ?? logicalWorking,
      latestCapturedVersionNumber: draftIdentity?.latest_captured_version_number ?? null,
      latestCapturedVersionStatus: draftIdentity?.latest_captured_version_status ?? null,
      pendingApprovalRequestId: pendingRequestId(pendingDetail as Parameters<typeof pendingRequestId>[0]),
      agreementStatus: agreementStatus as Record<string, unknown> | null,
      versions,
      scenarios: null,
      renewalReview,
      additionalCostCatalog: costsApi,
      hoursPerMonth:
        parseCapturedHoursPerMonth(
          (draft as { hours_per_month?: string | number | null } | null)?.hours_per_month,
        ) ?? resolveHoursPerMonth(null),
    },
  };
}