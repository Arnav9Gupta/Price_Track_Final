import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import {
  AppDataProvider,
  type AppDataContextValue,
  type LiveCaseActions,
  type LiveCaseBundle,
  type LiveScenarioState,
} from '../context/AppDataContext';
import { logScenarioDiag, scenarioCatalogSummary } from './liveScenarioDiagnostics';
import type { AppDatabase, NavEntry, OdcRow, UiState } from '../domain/types';
import { defaultUiState } from '../state/defaultUi';
import { latest } from '../domain/permissions';
import { findCase, openCaseWork, viewVersion } from '../preview/previewActions';
import {
  activePersonaFromSession,
  fetchSession,
  LiveApiError,
  liveApiErrorMessage,
  loadOpportunities,
  loadOpportunitiesForPricingCases,
  loadPricingCases,
  loadPricingCasesDashboardContext,
  loadPricingCasesLiveSummary,
  logout,
  switchDevPersona,
  postApprovalSubmit,
  fetchApprovalSubmitPreview,
  postApprovalDecision,
  fetchNotificationInbox,
  postNotificationRead,
  postFinancialCalculate,
  fetchAdditionalCosts,
  putAdditionalCosts,
  saveDraftRevision,
  fetchVersionSnapshot,
  postCreatePricingRevision,
  fetchApprovalForVersion,
  fetchApprovalReadiness,
} from '../services/liveApiAdapter';
import { needsExplicitReworkRevision } from './liveReworkDraft';
import { applyVersionApprovalView, type VersionApprovalDetail } from './liveApprovalByVersion';
import { pendingRequestId } from './liveApprovalRoute';
import { defaultOpenVersionNumber } from './liveVersionLifecycle';
import { buildFinancialCalculateBody } from './liveFinancialCalculate';
import { saveAdditionalCostsOnly } from './liveAdditionalCostsSave';
import { refreshWorkspaceFinancialPreview } from './liveAdditionalCostsAfterSave';
import {
  benchAssumptionDirty,
  captureBenchBaseline,
  captureResourceBaseline,
  needsDraftRevisionCapture,
  preserveResourceBaselineOnOdcMerge,
} from './liveResourceBaseline';
import { patchWorkingDraftOdcInDb } from './liveCaseWorkOdcPatch';
import { resolveSavedCalculationForBundle } from './liveSavedCalculationSnapshot';
import { mapVersionSnapshotFinancial, mapVersionSnapshotToWork, type ApiVersionSnapshot } from './liveVersionSnapshot';
import {
  liveAdditionalCostsDirty,
  liveWorkspacePending,
  liveWorkspacePendingExcludingBench,
  liveResourcesDirty,
  liveBenchAssumptionDirty,
} from './liveWorkspaceDomains';
import { draftCostMasterReconciliationNotice } from './liveDraftCostReconciliation';
import { mergeUnsavedBenchAfterHydrate } from './liveHydrationWork';
import { benchUiPercentToApiFraction } from './liveBenchAssumptions';
import {
  liveFinancialInputSignature,
  shouldApplyWorkspaceFinancialPreview,
} from './liveWorkspaceFinancialPreview';
import { additionalCostsPending } from '../domain/odc';
import { fetchCostMasterIntoDb } from './liveCostMaster';
import { stampRenewalColaFromMaster, syncPricingCaseRenewalColaFromReview } from './liveColaHydration';
import {
  persistResolvableResourceRates,
  removePersistedResource,
  workHasResolvableUnpersistedRates,
} from './liveResourceSync';
import {
  LiveWorkspaceSaveError,
  ensureEditableWorkingDraft,
  liveWorkspaceSaveBlockedReason,
  saveLiveWorkspaceDraft,
} from './liveWorkspaceSave';
import type { WorkCopy } from '../domain/types';
import type { ApiOpportunity, ApiPricingCase } from './apiTypes';
import {
  normalizeDashboardContextList,
  normalizeLiveSummaryList,
  normalizeOpportunityList,
  normalizePricingCaseList,
} from './apiNormalize';
import { emptyLiveDatabase, mapAdditionalCosts, mapDashboardCase, mapOpportunityIndex, normalizeOpportunityKey } from './liveMappers';
import type { ApiAdditionalCost } from './apiTypes';
import { hydratePricingCase, type HydratePricingCaseOptions } from './hydrateCase';
import { logWorkingDraftDiag } from './liveWorkingDraftDiag';
import { buildStagingScenarioCreateBody } from './liveScenarioStagingCreate';
import {
  fetchCurrentDraftEnginePreview,
  applyScenarioCatalogToState,
  createScenarioCatalogRefreshGuard,
  EMPTY_SCENARIO_STATE,
  fetchScenarioCatalog,
  mergeScenarioViewIntoCatalog,
  mergeScenariosIntoCase,
  preserveScenarioFieldsOnHydrate,
  reconcileScenarioCatalog,
  resolveScenarioCatalogFloor,
  resolveScenarioMergeVersion,
  runApplyScenario,
  runCreateScenario,
  runDeleteScenario,
  runScenarioCompare,
} from './liveScenarioSync';
import { compareSelectorToApi } from './liveScenarioMappers';
import { compareRequestKey, compareSelectorKey, shouldSkipCompareFetch } from './liveScenarioCompareLifecycle';
import { displayScenarioLabel, nextScenarioName, parseScenarioDisplayNumber } from './liveScenarioNaming';
import { duplicateScenarioUserMessage, parseDuplicateScenarioConflict } from './liveScenarioDuplicate';
import { normalizePersonaEmail } from './livePersonaAuth';
import { demoUserForSessionEmail, LOCAL_DEV_PERSONAS, personaUidForEmail } from './localDevPersonas';
import { mapInboxNotifications } from './liveNotifications';
import { submitPreviewDialogHtml } from './liveApprovalSubmitDialog';
import { liveSubmitDiag } from './liveSubmitDiagnostics';
import { patchCaseApprovedQuote } from './liveApprovedQuote';
import { defaultFilters } from '../state/defaultUi';
import type { ApiScenarioComparison } from './apiTypes';
import { fetchAdministrationAccess, fetchAdministrationMeta, fetchRegionalColaMaster } from './liveAdminApi';

const COMPARE_FAIL_COOLDOWN_MS = 12_000;
const STAGED_FINANCIAL_DEBOUNCE_MS = 450;

type ToastFn = AppDataContextValue['toast'];

function upsertCase(cases: AppDatabase['cases'], row: AppDatabase['cases'][number]) {
  const idx = cases.findIndex((c) => c.id === row.id);
  if (idx < 0) return [...cases, row];
  const next = [...cases];
  next[idx] = row;
  return next;
}

export function LiveProvider({
  children,
  toast,
  sessionEmail,
}: {
  children: ReactNode;
  toast: ToastFn;
  sessionEmail: string;
}) {
  const [db, setDbState] = useState<AppDatabase>(() => emptyLiveDatabase([]));
  const [ui, setUiState] = useState<UiState>(defaultUiState);
  const [loading, setLoading] = useState(true);
  const [bootstrapError, setBootstrapError] = useState('');
  const [liveCaseBundle, setLiveCaseBundle] = useState<LiveCaseBundle | null>(null);
  const [liveScenarioCatalog, setLiveScenarioCatalog] = useState<LiveScenarioState | null>(null);
  const [liveScenarioCatalogCaseId, setLiveScenarioCatalogCaseId] = useState<string | null>(null);
  const [liveCaseLoading, setLiveCaseLoading] = useState(false);
  const [liveCaseHydrateError, setLiveCaseHydrateError] = useState<string | null>(null);
  const oppIndexRef = useRef(new Map<string, ApiOpportunity>());
  const dialogResolver = useRef<((v: string) => void) | null>(null);
  const additionalSaveInFlight = useRef(false);
  const workspaceSaveInFlight = useRef(false);
  const scenarioInFlight = useRef(false);
  const liveCaseBundleRef = useRef<LiveCaseBundle | null>(null);
  liveCaseBundleRef.current = liveCaseBundle;
  const liveScenarioCatalogRef = useRef<LiveScenarioState | null>(null);
  liveScenarioCatalogRef.current = liveScenarioCatalog;
  const uiRef = useRef(ui);
  uiRef.current = ui;
  const dbRef = useRef(db);
  dbRef.current = db;
  const compareInFlightRef = useRef<string | null>(null);
  const compareFailedAtRef = useRef<Map<string, number>>(new Map());
  const scenarioCatalogRefreshGuard = useRef(createScenarioCatalogRefreshGuard());
  const compareErrorToastedRef = useRef<Set<string>>(new Set());
  const stagedFinancialSeqRef = useRef(0);
  const stagedFinancialTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const personaEpochRef = useRef(0);
  const versionApprovalEpochRef = useRef(0);
  const sessionBootstrapRef = useRef(0);
  const submitInFlight = useRef(false);

  const [sessionUserId, setSessionUserId] = useState('');
  const [actorUserId, setActorUserId] = useState<string | null>(null);
  const [activeSessionEmail, setActiveSessionEmail] = useState(sessionEmail);
  const [livePersonaEpoch, setLivePersonaEpoch] = useState(0);
  const [liveAdminAreas, setLiveAdminAreas] = useState<string[]>([]);

  const stalePersona = useCallback((epoch: number) => epoch !== personaEpochRef.current, []);

  const markNotificationRead = useCallback(async (id: string) => {
    try {
      await postNotificationRead(id);
    } catch {
      /* keep local read state */
    }
  }, []);

  const refreshInbox = useCallback(
    async (epoch = personaEpochRef.current, userId?: string) => {
      const recipientKey = userId || sessionUserId || activeSessionEmail || '';
      if (!recipientKey) return;
      try {
        const inbox = (await fetchNotificationInbox()) as { notifications?: unknown[] };
        if (stalePersona(epoch)) return;
        setDbState((d) => ({ ...d, notifs: mapInboxNotifications(inbox?.notifications, recipientKey) }));
      } catch {
        if (!stalePersona(epoch)) {
          setDbState((d) => ({ ...d, notifs: [] }));
        }
      }
    },
    [activeSessionEmail, sessionUserId, stalePersona],
  );

  const syncSessionFinancial = useCallback(async (email: string) => {
    const session = await fetchSession();
    const uid = personaUidForEmail(email);
    if (!uid) return;
    setDbState((prev) => ({
      ...prev,
      costPerm: { ...prev.costPerm, [uid]: session.financial_permission === true },
    }));
  }, []);

  const refreshLiveCostMaster = useCallback(async () => {
    try {
      const { costMaster, configured } = await fetchCostMasterIntoDb();
      setDbState((prev) => ({
        ...prev,
        costMaster: { ...prev.costMaster, ...costMaster },
        costMasterConfigured: configured,
      }));
    } catch {
      /* prototype fallback remains in calc */
    }
  }, []);

  const refreshLiveCola = useCallback(async () => {
    try {
      const master = await fetchRegionalColaMaster();
      setDbState((prev) => ({
        ...prev,
        cola: master.rules.map((r) => ({
          region: r.region,
          pct: r.pct,
          by: r.by,
          effective: r.effective || '',
          annual: r.annual || '',
        })),
      }));
    } catch {
      /* keep prior cola */
    }
  }, []);

  const applyActivePersona = useCallback((email: string, userId: string, actorId?: string | null) => {
    if (typeof email !== 'string' || typeof userId !== 'string' || !email.trim() || !userId.trim()) {
      return;
    }
    const normalizedEmail = email.trim().toLowerCase();
    setActiveSessionEmail(normalizedEmail);
    setSessionUserId(userId.trim());
    if (actorId) setActorUserId(actorId);
    const uid = personaUidForEmail(normalizedEmail);
    if (uid) {
      setUiState((prev) => (prev.uid === uid ? prev : { ...prev, uid }));
    }
  }, []);

  useEffect(() => {
    const bootstrapId = ++sessionBootstrapRef.current;
    void fetchSession()
      .then(async (s) => {
        if (bootstrapId !== sessionBootstrapRef.current) return;
        const active = activePersonaFromSession(s);
        if (!active) return;
        applyActivePersona(active.email, active.user_id, s.actor_user_id ?? null);
        try {
          await refreshInbox(personaEpochRef.current, active.user_id);
        } catch {
          /* inbox unavailable without notification_event */
        }
      })
      .catch(() => undefined);
    // Initial session only — do not resync from LiveApp prop (stays at login email after persona switch).
  }, [applyActivePersona, refreshInbox]);

  const user = useMemo(() => {
    const mapped = demoUserForSessionEmail(activeSessionEmail, sessionUserId);
    if (liveCaseBundle?.resourcesWritable === false && mapped.cls === 'est') {
      return {
        ...mapped,
        role: mapped.role || 'Signed in · read-only on this draft',
      };
    }
    return mapped;
  }, [activeSessionEmail, liveCaseBundle?.resourcesWritable, sessionUserId]);

  const persist = useCallback(() => undefined, []);

  const setDb = useCallback((fn: (db: AppDatabase) => AppDatabase) => {
    setDbState((prev) => fn(prev));
  }, []);

  const reloadAdminAccess = useCallback(async (): Promise<string[]> => {
    try {
      const allowed = await fetchAdministrationAccess();
      if (!allowed) {
        setLiveAdminAreas([]);
        return [];
      }
      const meta = await fetchAdministrationMeta();
      const areas = meta.areas ?? [];
      setLiveAdminAreas(areas);
      return areas;
    } catch {
      setLiveAdminAreas([]);
      return [];
    }
  }, []);

  const reloadDashboard = useCallback(async () => {
    let caseRows: ApiPricingCase[] = [];
    let oppRows: ApiOpportunity[] = [];
    let ctxByCase = new Map<string, import('./apiTypes').ApiCaseDashboardContext>();
    let usedLiveSummary = false;
    try {
      const summaries = normalizeLiveSummaryList(await loadPricingCasesLiveSummary());
      if (summaries.length) {
        usedLiveSummary = true;
        caseRows = summaries.map((s) => s.case);
        oppRows = summaries.flatMap((s) => (s.opportunity ? [s.opportunity] : []));
        ctxByCase = new Map(
          summaries.flatMap((s) =>
            s.dashboard ? [[s.case.case_id.toLowerCase(), s.dashboard] as const] : [],
          ),
        );
      }
    } catch (e) {
      toast(`Live summary unavailable, using separate API calls: ${liveApiErrorMessage(e)}`);
    }
    if (!caseRows.length) {
      throw new Error(
        'No pricing cases returned — confirm FastAPI can reach PriceTrack_Dev and sandbox_project-track (GET /pricing-cases/live-summary).',
      );
    }
    if (!usedLiveSummary) {
      const rawCases = await loadPricingCases();
      caseRows = normalizePricingCaseList(rawCases);
      if (!caseRows.length) {
        if (!Array.isArray(rawCases) || rawCases.length === 0) {
          throw new Error(
            'No pricing cases in API response — confirm PriceTrack_Dev has rows and GET /pricing-cases?limit=100 after sign-in.',
          );
        }
        throw new Error(
          'Pricing cases response could not be parsed — expected case_id and opportunity_id on each row.',
        );
      }
      try {
        oppRows = normalizeOpportunityList(await loadOpportunitiesForPricingCases());
      } catch {
        try {
          oppRows = normalizeOpportunityList(await loadOpportunities());
        } catch (err) {
          toast(`Opportunity names unavailable (cases still load): ${liveApiErrorMessage(err)}`);
        }
      }
      try {
        const ctxRows = normalizeDashboardContextList(await loadPricingCasesDashboardContext());
        ctxByCase = new Map(ctxRows.map((row) => [row.case_id.toLowerCase(), row]));
      } catch (e) {
        toast(`Dashboard details partial (assignments/versions): ${liveApiErrorMessage(e)}`);
      }
    }
    const opps = mapOpportunityIndex(oppRows);
    oppIndexRef.current = opps;
    const cases = caseRows.map((row) =>
      mapDashboardCase(
        row,
        opps.get(normalizeOpportunityKey(row.opportunity_id)),
        ctxByCase.get(row.case_id.toLowerCase()),
      ),
    );
    setDbState(emptyLiveDatabase(cases));
  }, [toast]);

  useEffect(() => {
    (async () => {
      try {
        await reloadDashboard();
        await reloadAdminAccess();
        await refreshLiveCola();
        await refreshLiveCostMaster();
        const session = await fetchSession().catch(() => null);
        if (session?.email) await syncSessionFinancial(session.email);
      } catch (e) {
        setBootstrapError(liveApiErrorMessage(e));
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshLiveCola, refreshLiveCostMaster, reloadAdminAccess, reloadDashboard, syncSessionFinancial]);

  const setUi = useCallback((patch: Partial<UiState> | ((prev: UiState) => Partial<UiState>)) => {
    setUiState((prev) => ({ ...prev, ...(typeof patch === 'function' ? patch(prev) : patch) }));
  }, []);

  const ask = useCallback(
    (title: string, message: string, buttons: { label: string; value: string; className?: string }[]) =>
      new Promise<string>((resolve) => {
        dialogResolver.current = resolve;
        setUi({ dialog: { title, message, buttons } });
      }),
    [setUi],
  );

  const resolveDialog = useCallback((value: string) => {
    dialogResolver.current?.(value);
    dialogResolver.current = null;
    setUi({ dialog: null });
  }, [setUi]);

  const resetAll = useCallback(() => {
    void reloadDashboard().then(() => toast('Pricing cases refreshed from FastAPI')).catch((e) => toast(liveApiErrorMessage(e)));
  }, [reloadDashboard, toast]);

  const snapshotNav = useCallback((prev: UiState): NavEntry => {
    return {
      page: prev.page,
      adm: prev.adm,
      open: prev.open ? { ...prev.open } : null,
      overlayExpanded: prev.overlayExpanded,
      anchor: prev.caseScrollAnchor,
    };
  }, []);

  const pushNav = useCallback(() => {
    setUiState((prev) => ({ ...prev, navStack: [...prev.navStack, snapshotNav(prev)] }));
  }, [snapshotNav]);

  const restoreOpen = useCallback(
    (entry: NavEntry, prev: UiState) => {
      if (!entry.open) {
        return { ...prev, open: null, work: null, dirty: false, overlayExpanded: entry.overlayExpanded, caseScrollAnchor: entry.anchor };
      }
      const c = findCase(db, entry.open.id);
      if (!c) return { ...prev, open: null, work: null };
      const v = viewVersion(c, entry.open);
      const work = openCaseWork(c, v);
      return {
        ...prev,
        open: entry.open,
        work,
        dirty: false,
        persistedResourceSig: captureResourceBaseline(work),
        persistedBenchSig: captureBenchBaseline(work),
        overlayExpanded: entry.overlayExpanded,
        caseScrollAnchor: entry.anchor,
        scenarioOpen: null,
        additionalDraft: null,
        scenarioStagingWork: null,
      };
    },
    [db],
  );

  const refreshScenariosForCase = useCallback(
    async (caseId: string, versionN?: number, floorCatalog?: LiveScenarioState) => {
      const epoch = personaEpochRef.current;
      const refreshToken = scenarioCatalogRefreshGuard.current.begin(caseId);
      let priorCatalog = resolveScenarioCatalogFloor(
        dbRef.current,
        caseId,
        liveCaseBundleRef.current,
        uiRef.current.open?.v,
        liveScenarioCatalogRef.current,
      );
      if (floorCatalog) {
        priorCatalog = reconcileScenarioCatalog(priorCatalog, floorCatalog);
      }
      const draftId = liveCaseBundleRef.current?.workingDraftId ?? null;
      const commitCatalog = (
        catalog: LiveScenarioState,
        source: string,
        compare: LiveScenarioState['compare'],
        compareKey: LiveScenarioState['compareKey'],
        enginePreview: LiveScenarioState['currentDraftEnginePreview'],
      ) => {
        const bundleNow = liveCaseBundleRef.current;
        const targetVersion =
          versionN ??
          resolveScenarioMergeVersion(dbRef.current, caseId, bundleNow, uiRef.current.open?.v);
        logScenarioDiag('scenario_catalog_committed', {
          caseId,
          draftId,
          selectedVersion: uiRef.current.open?.v ?? null,
          logicalWorkingVersion:
            bundleNow?.logicalWorkingVersionNumber ?? bundleNow?.activeWorkingVersionNumber ?? null,
          requestSeq: refreshToken,
          source,
          ...scenarioCatalogSummary(catalog),
        });
        setLiveScenarioCatalog(catalog);
        setLiveScenarioCatalogCaseId(caseId);
        applyScenarioCatalogToState(
          setDbState,
          setLiveCaseBundle,
          caseId,
          catalog,
          targetVersion,
          compare,
          enginePreview,
          bundleNow,
        );
        return targetVersion;
      };
      try {
        const bundleNow = liveCaseBundleRef.current;
        const priorCompare = priorCatalog.compare ?? bundleNow?.scenarios?.compare ?? null;
        const priorCompareKey = priorCatalog.compareKey ?? bundleNow?.scenarios?.compareKey ?? null;
        const catalog = await fetchScenarioCatalog(caseId, {
          draftId,
          onHeaders: (headerCatalog) => {
            if (stalePersona(epoch)) return;
            if (!scenarioCatalogRefreshGuard.current.isLatest(caseId, refreshToken)) return;
            const reconciledHeaders = reconcileScenarioCatalog(priorCatalog, headerCatalog);
            commitCatalog(
              {
                ...reconciledHeaders,
                compare: priorCompare,
                compareKey: priorCompareKey,
                currentDraftEnginePreview: bundleNow?.scenarios?.currentDraftEnginePreview ?? null,
              },
              'list_headers',
              priorCompare,
              priorCompareKey,
              bundleNow?.scenarios?.currentDraftEnginePreview ?? null,
            );
          },
        });
        let enginePreview: Record<string, unknown> | null = null;
        try {
          enginePreview = await fetchCurrentDraftEnginePreview(caseId);
        } catch {
          enginePreview = null;
        }
        if (stalePersona(epoch)) return;
        if (!scenarioCatalogRefreshGuard.current.isLatest(caseId, refreshToken)) return;
        const reconciled = reconcileScenarioCatalog(priorCatalog, {
          ...catalog,
          compare: priorCompare,
          compareKey: priorCompareKey,
          currentDraftEnginePreview: enginePreview,
        });
        commitCatalog(
          reconciled,
          'list_details',
          priorCompare,
          priorCompareKey,
          enginePreview ?? reconciled.currentDraftEnginePreview,
        );
        for (const key of [...compareFailedAtRef.current.keys()]) {
          if (key.startsWith(`${caseId}|`)) compareFailedAtRef.current.delete(key);
        }
        compareErrorToastedRef.current.clear();
      } catch (e) {
        toast(`Scenario list refresh failed: ${liveApiErrorMessage(e)}. Showing last loaded catalog.`);
        throw e;
      }
    },
    [stalePersona, toast],
  );

  const openCaseHydrated = useCallback(
    async (id: string, anchor?: string, hydrateOpts?: HydratePricingCaseOptions): Promise<boolean> => {
      const epoch = personaEpochRef.current;
      if (stalePersona(epoch)) return false;
      const previousOpen = uiRef.current.open?.id === id ? uiRef.current.open.v : null;
      const priorWork = uiRef.current.open?.id === id ? uiRef.current.work : null;
      const priorBenchDirty = benchAssumptionDirty(priorWork, uiRef.current.persistedBenchSig);
      const priorResourceDirty = liveResourcesDirty(priorWork, uiRef.current.persistedResourceSig);
      const priorDirty =
        Boolean(priorWork) && (uiRef.current.dirty || priorResourceDirty || priorBenchDirty);
      logWorkingDraftDiag('hydrate_start', {
        caseId: id,
        selectedVersion: previousOpen,
        bundle: liveCaseBundleRef.current,
      });
      logScenarioDiag('scenario_hydrate_start', {
        caseId: id,
        draftId: liveCaseBundleRef.current?.workingDraftId ?? null,
        selectedVersion: previousOpen,
        logicalWorkingVersion: liveCaseBundleRef.current?.logicalWorkingVersionNumber ?? null,
        ...scenarioCatalogSummary(liveScenarioCatalog),
        source: 'openCaseHydrated',
      });
      setLiveCaseHydrateError(null);
      if (uiRef.current.open?.id !== id) {
        setLiveScenarioCatalog(null);
        setLiveScenarioCatalogCaseId(null);
      }
      setLiveCaseBundle(null);
      setUi((prev) => ({
        ...prev,
        open: { id, v: prev.open?.id === id ? prev.open.v : (findCase(db, id)?.vs.at(-1)?.n ?? 1), an: anchor },
        work: null,
        dirty: false,
        additionalDraft: null,
      }));
      setLiveCaseLoading(true);
      try {
        const { pricingCase: hydrated, bundle } = await hydratePricingCase(id, oppIndexRef.current, {
          ...hydrateOpts,
          previousOpenVersion: hydrateOpts?.previousOpenVersion ?? previousOpen,
        });
        const openN = bundle.openVersionNumber ?? defaultOpenVersionNumber(hydrated.vs);
        if (stalePersona(epoch)) return false;
        const priorCase = findCase(dbRef.current, id);
        let pricingCase = preserveScenarioFieldsOnHydrate(priorCase, {
          ...hydrated,
          vs: hydrated.vs.map((v) => ({ ...v })),
        });
        pricingCase = syncPricingCaseRenewalColaFromReview(
          pricingCase,
          bundle.renewalReview as import('./liveRenewalReviewState').RenewalReviewApi | null,
        );
        const dbForCola: AppDatabase = { ...db, cases: upsertCase(db.cases, pricingCase) };
        stampRenewalColaFromMaster(dbForCola, pricingCase);
        setDbState((d) => ({ ...d, cases: upsertCase(d.cases, pricingCase) }));
        setLiveCaseBundle(bundle);
        setLiveCaseHydrateError(null);
        const c = pricingCase;
        const v = viewVersion(c, { id, v: openN });
        const hydratedWork = openCaseWork(c, v);
        const work = mergeUnsavedBenchAfterHydrate(priorWork, hydratedWork, priorDirty);
        const baseline = captureResourceBaseline(hydratedWork);
        const benchBaseline = captureBenchBaseline(hydratedWork);
        const dirtyAfter =
          liveResourcesDirty(work, baseline) || benchAssumptionDirty(work, benchBaseline);
        setUi((prev) => ({
          navStack: prev.open ? prev.navStack : [...prev.navStack, snapshotNav(prev)],
          open: { id, v: openN, an: anchor },
          work,
          dirty: dirtyAfter,
          persistedResourceSig: baseline,
          persistedBenchSig: benchBaseline,
          serverResourceBaselineSig: baseline,
          liveWorkingStash: null,
          historicalVersionWork: null,
          historicalVersionHoursPerMonth: null,
          historicalVersionFinancial: null,
          menu: null,
          additionalDraft: null,
          additionalExpanded: false,
          scenarioStagingWork: null,
          scenarioOpen: null,
          overlayExpanded: false,
        }));
        if (
          bundle.draftStatus === 'Editable' &&
          !priorDirty &&
          !hydrateOpts?.preserveWorkingVersion
        ) {
          const reconcileNotice = draftCostMasterReconciliationNotice(hydratedWork);
          if (reconcileNotice) toast(reconcileNotice);
        }
        logWorkingDraftDiag('hydrate_complete', {
          caseId: id,
          pricingCase,
          bundle,
          selectedVersion: openN,
        });
        logScenarioDiag('scenario_hydrate_complete', {
          caseId: id,
          draftId: bundle.workingDraftId ?? null,
          selectedVersion: openN,
          logicalWorkingVersion: bundle.logicalWorkingVersionNumber ?? null,
          ...scenarioCatalogSummary(liveScenarioCatalog),
          source: 'openCaseHydrated',
        });
        const previewCtx = {
          requestSeq: ++stagedFinancialSeqRef.current,
          personaEpoch: personaEpochRef.current,
          caseId: id,
          inputSignature: liveFinancialInputSignature(work),
          draftRevision: bundle.draftRevision,
          workingDraftId: bundle.workingDraftId ?? null,
          openVersion: openN,
        };
        const previewRefs = {
          stagedFinancialSeqRef,
          personaEpochRef,
          uiRef,
          liveCaseBundleRef,
        };
        void refreshWorkspaceFinancialPreview(
          { postFinancialCalculate },
          id,
          work,
          dbForCola,
          { hoursPerMonth: bundle.hoursPerMonth, live: true },
        ).then((fin) => {
          if (!shouldApplyWorkspaceFinancialPreview(previewCtx, previewRefs)) return;
          setLiveCaseBundle((b) => (b ? { ...b, financial: fin } : b));
        });
        return true;
      } catch (e) {
        const message = liveApiErrorMessage(e);
        if (!stalePersona(epoch)) {
          setLiveCaseHydrateError(message);
          setLiveCaseBundle(null);
          setUi((prev) => (prev.open?.id === id ? { ...prev, work: null, dirty: false } : prev));
          toast(message);
        }
        return false;
      } finally {
        if (!stalePersona(epoch)) setLiveCaseLoading(false);
      }
    },
    [db, setUi, snapshotNav, stalePersona, toast],
  );

  const openCase = useCallback(
    (id: string, anchor?: string) => {
      void openCaseHydrated(id, anchor);
    },
    [openCaseHydrated],
  );

  const deckBack = useCallback(() => {
    setUiState((prev) => {
      if (!prev.navStack.length) return prev;
      const navStack = [...prev.navStack];
      const n = navStack.pop() as NavEntry;
      return { ...restoreOpen(n, { ...prev, navStack }), navStack };
    });
  }, [restoreOpen]);

  const closeCase = useCallback(() => {
    setLiveCaseBundle(null);
    setLiveScenarioCatalog(null);
    setLiveScenarioCatalogCaseId(null);
    setLiveCaseHydrateError(null);
    setUiState((prev) => {
      if (prev.open) {
        return { ...prev, open: null, work: null, dirty: false, scenarioOpen: null, scenarioStagingWork: null, additionalDraft: null, overlayExpanded: false };
      }
      if (!prev.navStack.length) {
        return { ...prev, open: null, work: null, dirty: false, scenarioOpen: null, scenarioStagingWork: null, additionalDraft: null };
      }
      const navStack = [...prev.navStack];
      const n = navStack.pop() as NavEntry;
      return restoreOpen(n, { ...prev, navStack });
    });
  }, [restoreOpen]);

  const compareScenariosApi = useCallback(
    async (fromKey: string, toKey: string) => {
      const caseId = ui.open?.id;
      if (!caseId) return;
      const scenarios = liveCaseBundleRef.current?.scenarios;
      if (!scenarios) return;
      if (fromKey !== 'current' && toKey !== 'current' && !scenarios.headers.length) return;

      const selectorKey = compareSelectorKey(fromKey, toKey);
      const requestKey = compareRequestKey(caseId, fromKey, toKey);
      const now = Date.now();
      if (
        shouldSkipCompareFetch({
          requestKey,
          selectorKey,
          cachedSelectorKey: scenarios.compareKey,
          inFlightKey: compareInFlightRef.current,
          failedAt: compareFailedAtRef.current.get(requestKey),
          now,
          failCooldownMs: COMPARE_FAIL_COOLDOWN_MS,
        })
      ) {
        return;
      }
      if (scenarios.compareKey === selectorKey && scenarios.compare) return;

      const left = compareSelectorToApi(fromKey, scenarios.headers, scenarios.viewsById);
      const right = compareSelectorToApi(toKey, scenarios.headers, scenarios.viewsById);
      if (!left || !right) {
        if (fromKey === 'base' || toKey === 'base') return;
        if (!compareErrorToastedRef.current.has(requestKey)) {
          compareErrorToastedRef.current.add(requestKey);
          toast('Compare unavailable — reload the scenario catalog or reselect saved scenarios.');
        }
        return;
      }

      compareInFlightRef.current = requestKey;
      try {
        const result = (await runScenarioCompare(caseId, left, right)) as ApiScenarioComparison;

        setLiveCaseBundle((b) => {
          if (!b?.scenarios) return b;
          const leftFp = (result.left as { financial_preview?: Record<string, unknown> } | undefined)
            ?.financial_preview;
          const rightFp = (result.right as { financial_preview?: Record<string, unknown> } | undefined)
            ?.financial_preview;
          const enginePreview =
            fromKey === 'current' && leftFp
              ? leftFp
              : toKey === 'current' && rightFp
                ? rightFp
                : b.scenarios.currentDraftEnginePreview;
          return {
            ...b,
            scenarios: {
              ...b.scenarios,
              compare: result,
              compareKey: selectorKey,
              currentDraftEnginePreview: enginePreview ?? b.scenarios.currentDraftEnginePreview,
            },
          };
        });
        compareFailedAtRef.current.delete(requestKey);
        compareErrorToastedRef.current.delete(requestKey);
      } catch (e) {
        compareFailedAtRef.current.set(requestKey, now);
        const msg = liveApiErrorMessage(e);
        if (!compareErrorToastedRef.current.has(requestKey)) {
          compareErrorToastedRef.current.add(requestKey);
          toast(msg);
        }
      } finally {
        if (compareInFlightRef.current === requestKey) compareInFlightRef.current = null;
      }
    },
    [toast, ui.open?.id],
  );

  const liveActions: LiveCaseActions = useMemo(() => {
    const actions = {
      saveDraft: async () => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        if (workspaceSaveInFlight.current) {
          toast('Save already in progress');
          return;
        }
        const work = uiRef.current.work;
        if (!work) {
          toast('Working draft not loaded');
          return;
        }
        const resourceDirty = liveResourcesDirty(work, uiRef.current.persistedResourceSig);
        const benchDirty = liveBenchAssumptionDirty(work, uiRef.current.persistedBenchSig);
        const acDirty = liveAdditionalCostsDirty(work, uiRef.current.additionalDraft);
        const ratesNeeded = workHasResolvableUnpersistedRates(work, dbRef.current);
        workspaceSaveInFlight.current = true;
        try {
          if (!resourceDirty && !acDirty && !ratesNeeded && benchDirty) {
            await ensureEditableWorkingDraft(caseId);
            const revNow = liveCaseBundleRef.current?.draftRevision;
            if (!revNow) {
              toast('Draft revision unavailable');
              return;
            }
            const saved = (await saveDraftRevision(caseId, revNow, {
              bench_loading_pct: benchUiPercentToApiFraction(work.bench),
            })) as {
              saved_revision?: string;
              saved_at?: string;
              saved_calculation?: Record<string, unknown> | null;
            };
            const savedCalc = resolveSavedCalculationForBundle(
              caseId,
              {
                saved_revision: saved?.saved_revision ?? null,
                draft_saved_at: saved?.saved_at ?? null,
                current_revision: saved?.saved_revision ?? revNow,
              },
              (saved?.saved_calculation as Record<string, unknown> | null) ?? null,
            );
            if (savedCalc.savedFinancial) {
              setLiveCaseBundle((b) =>
                b
                  ? {
                      ...b,
                      savedFinancial: savedCalc.savedFinancial,
                      draftSavedAt: savedCalc.draftSavedAt,
                      savedRevision: savedCalc.savedRevision,
                      draftRevision: saved?.saved_revision ?? b.draftRevision,
                    }
                  : b,
              );
            }
            const activeN =
              liveCaseBundleRef.current?.activeWorkingVersionNumber ?? uiRef.current.open?.v ?? null;
            await openCaseHydrated(caseId, undefined, {
              preferredOpenVersion: activeN,
              preserveWorkingVersion: true,
            });
            toast('Working draft revision saved');
            return;
          }
          if (resourceDirty || acDirty) {
            await ensureEditableWorkingDraft(caseId);
            const stagedOdc = uiRef.current.additionalDraft ?? work.odc;
            let catalog = liveCaseBundleRef.current?.additionalCostCatalog ?? [];
            if (acDirty && !catalog.length) {
              const catalogRaw = await fetchAdditionalCosts(caseId);
              catalog = Array.isArray(catalogRaw) ? (catalogRaw as ApiAdditionalCost[]) : [];
            }
            await saveLiveWorkspaceDraft(
              caseId,
              work,
              stagedOdc,
              { saveResources: true, saveAdditionalCosts: acDirty },
              catalog,
              dbRef.current,
            );
            const workspaceHydrated = await openCaseHydrated(caseId, undefined, {
              preserveWorkingVersion: true,
            });
            if (!workspaceHydrated) {
              toast('Could not refresh working draft after workspace save — Save Draft aborted');
              return;
            }
            if (workHasResolvableUnpersistedRates(uiRef.current.work!, dbRef.current)) {
              toast('Effective rates were not confirmed on the server — Save Draft aborted');
              return;
            }
          } else if (ratesNeeded) {
            await ensureEditableWorkingDraft(caseId);
            try {
              await persistResolvableResourceRates(caseId, work, dbRef.current);
            } catch (rateErr) {
              toast(
                `Effective rate persistence failed — Save Draft aborted. ${liveApiErrorMessage(rateErr)}`,
              );
              return;
            }
            const ratesHydrated = await openCaseHydrated(caseId, undefined, {
              preserveWorkingVersion: true,
            });
            if (!ratesHydrated) {
              toast('Could not refresh working draft after saving rates — Save Draft aborted');
              return;
            }
            if (workHasResolvableUnpersistedRates(uiRef.current.work!, dbRef.current)) {
              toast('Effective rates were not confirmed on the server — Save Draft aborted');
              return;
            }
          }

          const revAfterRates = liveCaseBundleRef.current?.draftRevision;
          if (!revAfterRates) {
            toast('Draft revision unavailable after refresh');
            return;
          }
          const freshWork = uiRef.current.work;
          if (!freshWork) {
            toast('Working draft unavailable after refresh');
            return;
          }
          if (
            liveWorkspacePendingExcludingBench(
              freshWork,
              uiRef.current.persistedResourceSig,
              uiRef.current.additionalDraft,
              dbRef.current,
            )
          ) {
            toast('Save draft first — workspace inputs are not fully persisted');
            return;
          }
          logWorkingDraftDiag('save_draft_revision_start', {
            caseId,
            pricingCase: findCase(dbRef.current, caseId),
            bundle: liveCaseBundleRef.current,
            selectedVersion: uiRef.current.open?.v ?? null,
          });
          const saved = (await saveDraftRevision(caseId, revAfterRates, {
            bench_loading_pct: benchUiPercentToApiFraction(freshWork.bench),
          })) as {
            saved_revision?: string;
            saved_at?: string;
            saved_calculation?: {
              saved_revision?: string;
              saved_at?: string;
              financial_preview?: Record<string, unknown> | null;
              available?: boolean;
            };
          };
          const savedCalc = resolveSavedCalculationForBundle(
            caseId,
            {
              saved_revision: saved?.saved_revision ?? null,
              draft_saved_at: saved?.saved_at ?? null,
              current_revision: saved?.saved_revision ?? null,
            },
            saved?.saved_calculation ?? null,
          );
          if (savedCalc.savedFinancial) {
            setLiveCaseBundle((b) =>
              b
                ? {
                    ...b,
                    savedFinancial: savedCalc.savedFinancial,
                    draftSavedAt: savedCalc.draftSavedAt,
                    savedRevision: savedCalc.savedRevision,
                  }
                : b,
            );
          }
          const calcAvailable = saved?.saved_calculation?.available === true;
          const calcBlockers = Array.isArray(
            (saved?.saved_calculation as { financial_preview?: { blockers?: string[] } } | undefined)
              ?.financial_preview?.blockers,
          )
            ? ((saved?.saved_calculation as { financial_preview: { blockers: string[] } }).financial_preview
                .blockers ?? [])
            : [];
          if (!calcAvailable) {
            toast(
              calcBlockers.length
                ? `Draft saved on server; saved financial calculation blocked — ${calcBlockers[0]}`
                : 'Draft saved on server; saved financial calculation is not available yet',
            );
          } else {
            toast('Working draft revision saved');
          }
          const activeN =
            liveCaseBundleRef.current?.activeWorkingVersionNumber ?? uiRef.current.open?.v ?? null;
          await openCaseHydrated(caseId, undefined, {
            preferredOpenVersion: activeN,
            preserveWorkingVersion: true,
          });
          logWorkingDraftDiag('save_draft_revision_complete', {
            caseId,
            pricingCase: findCase(dbRef.current, caseId),
            bundle: liveCaseBundleRef.current,
            selectedVersion: uiRef.current.open?.v ?? null,
          });
          try {
            const readiness = (await fetchApprovalReadiness(caseId)) as Record<string, unknown>;
            setLiveCaseBundle((b) => (b ? { ...b, approvalReadiness: readiness } : b));
          } catch {
            /* readiness is optional UI enrichment */
          }
        } catch (e) {
          toast(liveApiErrorMessage(e));
        } finally {
          workspaceSaveInFlight.current = false;
        }
      },
      createPricingRevision: async (sourceVersionNumber: number) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        try {
          await postCreatePricingRevision(caseId, sourceVersionNumber);
          toast(`Editable draft V${sourceVersionNumber + 1} created from V${sourceVersionNumber}`);
          await openCaseHydrated(caseId, 'sec-eff', {
            preferredOpenVersion: sourceVersionNumber + 1,
          });
          try {
            const readiness = (await fetchApprovalReadiness(caseId)) as Record<string, unknown>;
            setLiveCaseBundle((b) => (b ? { ...b, approvalReadiness: readiness } : b));
          } catch {
            /* optional */
          }
        } catch (e) {
          toast(liveApiErrorMessage(e));
        }
      },
      syncVersionApproval: async (versionNumber: number) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        const epoch = ++versionApprovalEpochRef.current;
        try {
          const detail = (await fetchApprovalForVersion(caseId, versionNumber)) as VersionApprovalDetail;
          if (epoch !== versionApprovalEpochRef.current) return;
          setLiveCaseBundle((b) =>
            b
              ? {
                  ...b,
                  approvalDetailsByVersion: {
                    ...(b.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null>),
                    [versionNumber]: detail?.request ? detail : null,
                  },
                  approvalDetail: (detail?.request ? detail : null) as Record<string, unknown>,
                  pendingApprovalRequestId: pendingRequestId(
                    detail as Parameters<typeof pendingRequestId>[0],
                  ),
                }
              : b,
          );
          setDbState((d) => {
            const row = findCase(d, caseId);
            if (!row) return d;
            return {
              ...d,
              cases: d.cases.map((c) =>
                c.id === caseId ? applyVersionApprovalView(c, versionNumber, detail?.request ? detail : null) : c,
              ),
            };
          });
        } catch (e) {
          if (epoch === versionApprovalEpochRef.current) {
            const err = e as { status?: number };
            if (err?.status === 404) {
              setLiveCaseBundle((b) =>
                b
                  ? {
                      ...b,
                      approvalDetailsByVersion: {
                        ...(b.approvalDetailsByVersion as Record<number, VersionApprovalDetail | null>),
                        [versionNumber]: null,
                      },
                      approvalDetail: null,
                      pendingApprovalRequestId: null,
                    }
                  : b,
              );
              setDbState((d) => ({
                ...d,
                cases: d.cases.map((c) =>
                  c.id === caseId ? applyVersionApprovalView(c, versionNumber, null) : c,
                ),
              }));
              return;
            }
            toast(liveApiErrorMessage(e));
          }
        }
      },
      loadHistoricalVersion: async (versionNumber: number) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        try {
          const raw = (await fetchVersionSnapshot(caseId, versionNumber)) as ApiVersionSnapshot;
          const work = mapVersionSnapshotToWork(raw);
          const fin = mapVersionSnapshotFinancial(raw);
          setUi((prev) => {
            const stash =
              prev.liveWorkingStash ??
              (prev.work
                ? {
                    work: prev.work,
                    persistedResourceSig: prev.persistedResourceSig,
                    persistedBenchSig: prev.persistedBenchSig,
                    additionalDraft: prev.additionalDraft,
                  }
                : null);
            return {
              ...prev,
              liveWorkingStash: stash,
              historicalVersionWork: work,
              historicalVersionHoursPerMonth: work.capturedHoursPerMonth ?? null,
              historicalVersionFinancial: fin,
              open: prev.open ? { ...prev.open, v: versionNumber } : prev.open,
            };
          });
        } catch (e) {
          toast(liveApiErrorMessage(e));
        }
      },
      saveWorkspaceDraft: async (work: WorkCopy, opts: { includeAdditionalCosts: boolean }) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        if (workspaceSaveInFlight.current) {
          toast('Save already in progress');
          return;
        }
        workspaceSaveInFlight.current = true;
        try {
        const resourceDirty = liveResourcesDirty(work, uiRef.current.persistedResourceSig);
        const benchDirty = liveBenchAssumptionDirty(work, uiRef.current.persistedBenchSig);
        const acDirty =
          opts.includeAdditionalCosts &&
          liveAdditionalCostsDirty(work, uiRef.current.additionalDraft);
        const ratePersistenceNeeded = workHasResolvableUnpersistedRates(work, dbRef.current);
        if (!resourceDirty && !acDirty && !ratePersistenceNeeded && !benchDirty) {
          toast('No unsaved workspace changes');
          return;
        }
        let bundle = liveCaseBundleRef.current;
        let blocked = liveWorkspaceSaveBlockedReason(bundle?.draftStatus, {
          permitted: bundle?.reopenPermitted,
          blockReason: bundle?.reopenBlockReason,
        });
        const caseRow = findCase(dbRef.current, caseId);
        const reworkRevision = caseRow ? needsExplicitReworkRevision(bundle, caseRow) : { required: false as const };
        if (blocked && reworkRevision.required) {
          try {
            await postCreatePricingRevision(caseId, reworkRevision.sourceVersion);
            await openCaseHydrated(caseId, 'sec-eff', {
              preferredOpenVersion: reworkRevision.sourceVersion + 1,
            });
            bundle = liveCaseBundleRef.current;
            blocked = liveWorkspaceSaveBlockedReason(bundle?.draftStatus, {
              permitted: bundle?.reopenPermitted,
              blockReason: bundle?.reopenBlockReason,
            });
          } catch (e) {
            toast(liveApiErrorMessage(e));
            return;
          }
        }
        if (blocked) {
          toast(blocked);
          return;
        }
        if (benchDirty && !resourceDirty && !acDirty && !ratePersistenceNeeded) {
          try {
            const ensured = await ensureEditableWorkingDraft(caseId);
            if (ensured.currentRevision) {
              setLiveCaseBundle((b) =>
                b ? { ...b, draftRevision: ensured.currentRevision ?? b.draftRevision } : b,
              );
            }
            const revNow = ensured.currentRevision ?? liveCaseBundleRef.current?.draftRevision;
            if (!revNow) {
              toast('Draft revision unavailable');
              return;
            }
            const saved = (await saveDraftRevision(caseId, revNow, {
              bench_loading_pct: benchUiPercentToApiFraction(work.bench),
            })) as {
              saved_revision?: string;
              saved_at?: string;
              saved_calculation?: Record<string, unknown> | null;
            };
            const savedCalc = resolveSavedCalculationForBundle(
              caseId,
              {
                saved_revision: saved?.saved_revision ?? null,
                draft_saved_at: saved?.saved_at ?? null,
                current_revision: saved?.saved_revision ?? revNow,
              },
              (saved?.saved_calculation as Record<string, unknown> | null) ?? null,
            );
            if (savedCalc.savedFinancial) {
              setLiveCaseBundle((b) =>
                b
                  ? {
                      ...b,
                      savedFinancial: savedCalc.savedFinancial,
                      draftSavedAt: savedCalc.draftSavedAt,
                      savedRevision: savedCalc.savedRevision,
                      draftRevision: saved?.saved_revision ?? b.draftRevision,
                    }
                  : b,
              );
            }
            const activeN =
              liveCaseBundleRef.current?.activeWorkingVersionNumber ?? uiRef.current.open?.v ?? null;
            await openCaseHydrated(caseId, undefined, {
              preferredOpenVersion: activeN,
              preserveWorkingVersion: true,
            });
            try {
              const readiness = (await fetchApprovalReadiness(caseId)) as Record<string, unknown>;
              setLiveCaseBundle((b) => (b ? { ...b, approvalReadiness: readiness } : b));
            } catch {
              /* optional */
            }
            toast('Working draft revision saved');
          } catch (e) {
            toast(liveApiErrorMessage(e));
          }
          return;
        }
        const stagedOdc = uiRef.current.additionalDraft ?? work.odc;
        let draftRevised = false;
        try {
          const ensured = await ensureEditableWorkingDraft(caseId);
          draftRevised = ensured.revised;
          if (draftRevised || ensured.draftStatus !== bundle?.draftStatus) {
            setLiveCaseBundle((b) =>
              b
                ? {
                    ...b,
                    draftStatus: ensured.draftStatus,
                    draftRevision: ensured.currentRevision ?? b.draftRevision,
                    resourcesWritable: ensured.resourcesWritable,
                    effectiveRatesWritable: ensured.effectiveRatesWritable,
                    reopenPermitted: false,
                    reopenBlockReason: null,
                  }
                : b,
            );
          }
          let catalog = liveCaseBundleRef.current?.additionalCostCatalog ?? [];
          if (acDirty && !catalog.length) {
            const catalogRaw = await fetchAdditionalCosts(caseId);
            catalog = Array.isArray(catalogRaw) ? (catalogRaw as ApiAdditionalCost[]) : [];
          }
          const result = await saveLiveWorkspaceDraft(
            caseId,
            work,
            stagedOdc,
            {
              saveResources: resourceDirty || ratePersistenceNeeded,
              saveAdditionalCosts: acDirty,
            },
            catalog,
            dbRef.current,
          );
          const refreshReadiness = async () => {
            const readiness = (await fetchApprovalReadiness(caseId)) as Record<string, unknown>;
            setLiveCaseBundle((b) => (b ? { ...b, approvalReadiness: readiness } : b));
          };
          const captureRevisionAfterWorkspaceSave = async (activeN: number | null | undefined) => {
            const bundleNow = liveCaseBundleRef.current;
            const revNow = bundleNow?.draftRevision;
            if (!revNow || bundleNow?.draftStatus !== 'Editable') return false;
            const benchDirtyNow = liveBenchAssumptionDirty(
              uiRef.current.work,
              uiRef.current.persistedBenchSig,
            );
            if (
              !needsDraftRevisionCapture({
                savedRevision: bundleNow.savedRevision,
                currentRevision: revNow,
                benchDirty: benchDirtyNow,
              })
            ) {
              return false;
            }
            if (
              liveWorkspacePendingExcludingBench(
                uiRef.current.work,
                uiRef.current.persistedResourceSig,
                uiRef.current.additionalDraft,
                dbRef.current,
              )
            ) {
              return false;
            }
            const saved = (await saveDraftRevision(caseId, revNow, {
              bench_loading_pct: benchUiPercentToApiFraction(uiRef.current.work?.bench),
            })) as {
              saved_revision?: string;
              saved_at?: string;
              saved_calculation?: Record<string, unknown> | null;
              logical_working_version_number?: number | null;
            };
            const savedCalc = resolveSavedCalculationForBundle(
              caseId,
              {
                saved_revision: saved?.saved_revision ?? null,
                draft_saved_at: saved?.saved_at ?? null,
                current_revision: saved?.saved_revision ?? revNow,
              },
              (saved?.saved_calculation as Record<string, unknown> | null) ?? null,
            );
            setLiveCaseBundle((b) =>
              b
                ? {
                    ...b,
                    draftRevision: saved?.saved_revision ?? b.draftRevision,
                    savedRevision: savedCalc.savedRevision,
                    draftSavedAt: savedCalc.draftSavedAt,
                    savedFinancial: savedCalc.savedFinancial,
                    logicalWorkingVersionNumber:
                      saved?.logical_working_version_number ?? b.logicalWorkingVersionNumber,
                    activeWorkingVersionNumber:
                      saved?.logical_working_version_number ?? b.activeWorkingVersionNumber,
                  }
                : b,
            );
            await openCaseHydrated(caseId, undefined, {
              preferredOpenVersion: activeN ?? saved?.logical_working_version_number ?? undefined,
              preserveWorkingVersion: true,
            });
            await refreshReadiness();
            logWorkingDraftDiag('workspace_save_revision_capture_complete', {
              caseId,
              pricingCase: findCase(dbRef.current, caseId),
              bundle: liveCaseBundleRef.current,
              selectedVersion: uiRef.current.open?.v ?? null,
            });
            return true;
          };
          if (result.resourcesSaved) {
            const activeBefore = liveCaseBundleRef.current?.activeWorkingVersionNumber ?? uiRef.current.open?.v;
            await openCaseHydrated(caseId, undefined, {
              preferredOpenVersion: activeBefore,
              preserveWorkingVersion: true,
            });
            await refreshReadiness();
            const captured = await captureRevisionAfterWorkspaceSave(activeBefore);
            if (captured) {
              toast('Draft saved and revision captured — ready for approval when checks pass');
            } else if (
              liveBenchAssumptionDirty(uiRef.current.work, uiRef.current.persistedBenchSig)
            ) {
              toast('Workspace saved; bench loading still needs Save draft revision');
            }
          } else if (result.additionalCostsSaved) {
            const costsRaw = await fetchAdditionalCosts(caseId);
            const rows = Array.isArray(costsRaw) ? (costsRaw as ApiAdditionalCost[]) : [];
            const odc = mapAdditionalCosts(rows);
            let workAfterOdc: WorkCopy | null = null;
            setUi((prev) => {
              if (!prev.work || prev.open?.id !== caseId) return prev;
              const merged = preserveResourceBaselineOnOdcMerge(prev.work, prev.persistedResourceSig, odc);
              workAfterOdc = merged.work;
              return {
                ...prev,
                work: merged.work,
                additionalDraft: null,
                dirty: merged.dirty,
                persistedResourceSig: merged.persistedResourceSig,
              };
            });
            setDbState((d) => patchWorkingDraftOdcInDb(d, caseId, odc));
            if (workAfterOdc) {
              const previewCtx = {
                requestSeq: ++stagedFinancialSeqRef.current,
                personaEpoch: personaEpochRef.current,
                caseId,
                inputSignature: liveFinancialInputSignature(workAfterOdc),
                draftRevision: liveCaseBundleRef.current?.draftRevision,
                workingDraftId: liveCaseBundleRef.current?.workingDraftId ?? null,
                openVersion: uiRef.current.open?.v ?? null,
              };
              const previewRefs = {
                stagedFinancialSeqRef,
                personaEpochRef,
                uiRef,
                liveCaseBundleRef,
              };
              const fin = await refreshWorkspaceFinancialPreview(
                { postFinancialCalculate },
                caseId,
                workAfterOdc,
                dbRef.current,
                {
                  hoursPerMonth: liveCaseBundleRef.current?.hoursPerMonth,
                  live: true,
                },
              );
              if (shouldApplyWorkspaceFinancialPreview(previewCtx, previewRefs)) {
                setLiveCaseBundle((b) => (b ? { ...b, financial: fin } : b));
              }
            }
          }
          if (result.currentRevision) {
            setLiveCaseBundle((b) =>
              b ? { ...b, draftRevision: result.currentRevision ?? b.draftRevision } : b,
            );
          }
          if (reworkRevision.required && result.resourcesSaved) {
            toast(`Revised draft created from V${reworkRevision.sourceVersion} and workspace saved`);
          } else if (draftRevised) {
            toast('Working draft reopened and workspace saved');
          } else {
            toast('Draft saved');
          }
        } catch (e) {
          if (e instanceof LiveWorkspaceSaveError) {
            toast(
              e.resourcesSaved
                ? `${e.message} — Additional Costs were not saved`
                : liveApiErrorMessage(e),
            );
            if (e.resourcesSaved) await openCaseHydrated(caseId);
          } else {
            toast(liveApiErrorMessage(e));
          }
        }
        } finally {
          workspaceSaveInFlight.current = false;
        }
      },
      saveAdditionalCosts: async (staged: OdcRow[]) => {
        const caseId = ui.open?.id;
        const rev = liveCaseBundleRef.current?.draftRevision;
        if (!caseId) return;
        if (!rev) {
          toast('Working draft revision unavailable — reload the case and try again');
          return;
        }
        if (additionalSaveInFlight.current) return;
        additionalSaveInFlight.current = true;
        try {
          let catalog = liveCaseBundleRef.current?.additionalCostCatalog ?? [];
          if (!catalog.length) {
            const catalogRaw = await fetchAdditionalCosts(caseId);
            catalog = Array.isArray(catalogRaw) ? (catalogRaw as ApiAdditionalCost[]) : [];
          }
          const { result, costsRaw } = await saveAdditionalCostsOnly(
            { putAdditionalCosts, fetchAdditionalCosts },
            caseId,
            rev,
            staged,
            catalog,
          );
          const rows = Array.isArray(costsRaw) ? (costsRaw as ApiAdditionalCost[]) : [];
          const odc = mapAdditionalCosts(rows);
          let workAfterOdc: WorkCopy | null = null;
          setUi((prev) => {
            if (!prev.work || prev.open?.id !== caseId) return prev;
            const merged = preserveResourceBaselineOnOdcMerge(prev.work, prev.persistedResourceSig, odc);
            workAfterOdc = merged.work;
            return {
              ...prev,
              work: merged.work,
              additionalDraft: null,
              dirty: merged.dirty,
              persistedResourceSig: merged.persistedResourceSig,
            };
          });
          setDbState((d) => patchWorkingDraftOdcInDb(d, caseId, odc));
          if (workAfterOdc) {
            const previewCtx = {
              requestSeq: ++stagedFinancialSeqRef.current,
              personaEpoch: personaEpochRef.current,
              caseId,
              inputSignature: liveFinancialInputSignature(workAfterOdc),
              draftRevision: liveCaseBundleRef.current?.draftRevision,
              workingDraftId: liveCaseBundleRef.current?.workingDraftId ?? null,
              openVersion: uiRef.current.open?.v ?? null,
            };
            const previewRefs = {
              stagedFinancialSeqRef,
              personaEpochRef,
              uiRef,
              liveCaseBundleRef,
            };
            const fin = await refreshWorkspaceFinancialPreview(
              { postFinancialCalculate },
              caseId,
              workAfterOdc,
              dbRef.current,
              {
                hoursPerMonth: liveCaseBundleRef.current?.hoursPerMonth,
                live: true,
              },
            );
            if (shouldApplyWorkspaceFinancialPreview(previewCtx, previewRefs)) {
              setLiveCaseBundle((b) => (b ? { ...b, financial: fin } : b));
            }
          }
          setLiveCaseBundle((b) =>
            b
              ? {
                  ...b,
                  draftRevision: result.current_revision ?? b.draftRevision,
                  additionalCostCatalog: rows,
                }
              : b,
          );
          toast('Additional Costs saved');
        } catch (e) {
          toast(liveApiErrorMessage(e));
        } finally {
          additionalSaveInFlight.current = false;
        }
      },
      deleteResourceRow: async (resourceId: string) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        try {
          await removePersistedResource(caseId, resourceId);
          await openCaseHydrated(caseId);
        } catch (e) {
          toast(liveApiErrorMessage(e));
          throw e;
        }
      },
      reloadOpenCase: async () => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        await openCaseHydrated(caseId);
      },
      submitForApproval: async () => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        liveSubmitDiag('submit clicked', {
          caseId,
          openVersion: uiRef.current.open?.v,
          pendingFlight: submitInFlight.current,
        });
        if (submitInFlight.current) return;
        const pending = liveWorkspacePending(
          uiRef.current.work,
          uiRef.current.persistedResourceSig,
          uiRef.current.additionalDraft,
          dbRef.current,
          uiRef.current.persistedBenchSig,
        );
        liveSubmitDiag('readiness workspace', { pendingSave: pending });
        if (pending) {
          if (
            liveBenchAssumptionDirty(uiRef.current.work, uiRef.current.persistedBenchSig) &&
            !liveResourcesDirty(uiRef.current.work, uiRef.current.persistedResourceSig) &&
            !liveAdditionalCostsDirty(uiRef.current.work, uiRef.current.additionalDraft)
          ) {
            toast('Save bench loading changes first');
          } else {
            toast('Save draft first — workspace inputs are not fully persisted');
          }
          return;
        }
        const pricingCase = findCase(dbRef.current, caseId);
        if (!pricingCase) {
          liveSubmitDiag('abort: pricing case missing in db state');
          return;
        }
        try {
          const preview = (await fetchApprovalSubmitPreview(caseId)) as Record<string, unknown>;
          if (!preview?.ready) {
            const blockers = Array.isArray(preview?.blockers) ? (preview.blockers as string[]) : ['Not ready'];
            toast(`Submit blocked: ${blockers[0]}`);
            return;
          }
          const html = submitPreviewDialogHtml(pricingCase, preview);
          const confirmed = await ask('Submit pricing version', html, [
            { label: 'Cancel', value: 'n' },
            { label: 'Confirm submission', value: 'y', className: 'p' },
          ]);
          if (confirmed !== 'y') return;
          submitInFlight.current = true;
          const result = (await postApprovalSubmit(caseId)) as {
            ready?: boolean;
            low_cm_notification_recorded?: boolean;
            workflow_status?: string;
          };
          await refreshInbox();
          if (result?.low_cm_notification_recorded) {
            toast('Submitted for approval · EVP low-margin notification recorded');
          } else {
            toast(result?.workflow_status ? `Submitted — ${result.workflow_status}` : 'Submitted for approval');
          }
          await openCaseHydrated(caseId, 'sec-rev');
        } catch (e) {
          liveSubmitDiag('submit-for-approval error', {
            message: liveApiErrorMessage(e),
            status: e instanceof LiveApiError ? e.status : undefined,
          });
          toast(`Approval submit blocked: ${liveApiErrorMessage(e)}`);
        } finally {
          submitInFlight.current = false;
        }
      },
      recordApprovalDecision: async (decision: 'Approved' | 'Returned', reason?: string) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        const requestId = liveCaseBundleRef.current?.pendingApprovalRequestId;
        if (!requestId) {
          toast('No pending approval request is loaded for this case');
          return;
        }
        if (decision === 'Returned' && !(reason ?? '').trim()) {
          toast('A reason is required to return for rework');
          return;
        }
        try {
          const kind = decision === 'Approved' ? 'approve' : 'request-changes';
          const result = (await postApprovalDecision(caseId, requestId, kind, reason)) as {
            workflow_status?: string;
            approved_quote_total_revenue?: string;
          };
          if (result.approved_quote_total_revenue) {
            const rev = Number(result.approved_quote_total_revenue);
            if (Number.isFinite(rev)) {
              setDbState((d) => ({
                ...d,
                cases: patchCaseApprovedQuote(d.cases, caseId, rev, 'Approved'),
              }));
            }
          }
          await refreshInbox();
          toast(result?.workflow_status ? `Decision recorded — ${result.workflow_status}` : 'Decision recorded');
          await openCaseHydrated(caseId, 'sec-rev');
        } catch (e) {
          toast(`Decision blocked: ${liveApiErrorMessage(e)}`);
        }
      },
      recordClientResponse: async () => {
        toast('Client agreement responses remain blocked until persistence contracts are verified.');
      },
      finalizeAgreement: async () => {
        toast('Agreement finalization remains blocked until persistence contracts are verified.');
      },
      refreshScenarios: async () => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        try {
          const mergeV = resolveScenarioMergeVersion(
            dbRef.current,
            caseId,
            liveCaseBundleRef.current,
            uiRef.current.open?.v,
          );
          await refreshScenariosForCase(caseId, mergeV);
        } catch {
          /* toast shown in refreshScenariosForCase */
        }
      },
      saveScenarioCapture: async (staging: WorkCopy, committedBaseline?: WorkCopy) => {
        const caseId = ui.open?.id;
        const committed = committedBaseline ?? ui.work;
        if (!caseId || !committed) return;
        if (scenarioInFlight.current) return;
        const catalogFloor = resolveScenarioCatalogFloor(
          dbRef.current,
          caseId,
          liveCaseBundleRef.current,
          uiRef.current.open?.v,
          liveScenarioCatalogRef.current,
        );
        const headers = catalogFloor.headers;
        const scenarioLabel = nextScenarioName(headers);
        const revision = liveCaseBundleRef.current?.draftRevision;
        scenarioInFlight.current = true;
        try {
          const catalog = (liveCaseBundleRef.current?.additionalCostCatalog ?? []) as import('./apiTypes').ApiAdditionalCost[];
          const { body, error } = buildStagingScenarioCreateBody(
            scenarioLabel,
            revision ?? '',
            committed,
            staging,
            catalog,
            dbRef.current,
          );
          if (error || !body) {
            toast(error ?? 'Scenario inputs are incomplete');
            return;
          }
          const created = (await runCreateScenario(caseId, body)) as import('./apiTypes').ApiScenarioView;
          logScenarioDiag('scenario_save_response', {
            caseId,
            draftId: liveCaseBundleRef.current?.workingDraftId ?? created.draft_id ?? null,
            selectedVersion: uiRef.current.open?.v ?? null,
            logicalWorkingVersion: liveCaseBundleRef.current?.logicalWorkingVersionNumber ?? null,
            scenarioCount: 1,
            scenarioIds: [created.scenario_id],
            scenarioNames: [created.scenario_name],
            source: 'POST_scenarios',
          });
          const mergeV = resolveScenarioMergeVersion(
            dbRef.current,
            caseId,
            liveCaseBundleRef.current,
            uiRef.current.open?.v,
          );
          const optimistic = mergeScenarioViewIntoCatalog(catalogFloor, created);
          setLiveScenarioCatalog(optimistic);
          setLiveScenarioCatalogCaseId(caseId);
          applyScenarioCatalogToState(
            setDbState,
            setLiveCaseBundle,
            caseId,
            optimistic,
            mergeV,
            liveCaseBundleRef.current?.scenarios?.compare ?? null,
            liveCaseBundleRef.current?.scenarios?.currentDraftEnginePreview ?? null,
            liveCaseBundleRef.current,
          );
          logScenarioDiag('scenario_catalog_committed', {
            caseId,
            draftId: liveCaseBundleRef.current?.workingDraftId ?? null,
            selectedVersion: uiRef.current.open?.v ?? null,
            logicalWorkingVersion: liveCaseBundleRef.current?.logicalWorkingVersionNumber ?? null,
            source: 'save_optimistic',
            ...scenarioCatalogSummary(optimistic),
          });
          await refreshScenariosForCase(caseId, mergeV, optimistic);
          toast(`${displayScenarioLabel(created.scenario_name, parseScenarioDisplayNumber(created.scenario_name, 0))} saved successfully · Working Draft unchanged`);
        } catch (e) {
          const duplicate = parseDuplicateScenarioConflict(e);
          if (duplicate) {
            toast(duplicateScenarioUserMessage(duplicate, headers, undefined));
          } else {
            toast(liveApiErrorMessage(e));
          }
        } finally {
          scenarioInFlight.current = false;
        }
      },
      applyScenarioApi: async (scenarioId: string, revision: string, scenarioLabel: string) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        if (scenarioInFlight.current) return;
        scenarioInFlight.current = true;
        try {
          await runApplyScenario(caseId, scenarioId, revision);
          await openCaseHydrated(caseId);
          await refreshScenariosForCase(caseId, uiRef.current.open?.v);
          setUi({ scenarioStagingWork: null, dirty: false, additionalDraft: null });
          toast(`${scenarioLabel} applied and saved to the working draft`);
        } catch (e) {
          toast(liveApiErrorMessage(e));
        } finally {
          scenarioInFlight.current = false;
        }
      },
      deleteScenarioApi: async (scenarioId: string, revision: string) => {
        const caseId = ui.open?.id;
        if (!caseId) return;
        if (scenarioInFlight.current) return;
        scenarioInFlight.current = true;
        try {
          await runDeleteScenario(caseId, scenarioId, revision);
          await refreshScenariosForCase(caseId, uiRef.current.open?.v);
          toast('Scenario deleted');
        } catch (e) {
          toast(liveApiErrorMessage(e));
        } finally {
          scenarioInFlight.current = false;
        }
      },
      compareScenariosApi,
      reconcileStagedFinancial: async (work: WorkCopy) => {
        if (additionalSaveInFlight.current) return;
        const caseId = ui.open?.id;
        if (!caseId) return;
        const body = buildFinancialCalculateBody(work, dbRef.current, liveCaseBundleRef.current?.hoursPerMonth ?? undefined, {
          live: true,
        });
        const previewCtx = {
          requestSeq: ++stagedFinancialSeqRef.current,
          personaEpoch: personaEpochRef.current,
          caseId,
          inputSignature: liveFinancialInputSignature(work),
          draftRevision: liveCaseBundleRef.current?.draftRevision,
          workingDraftId: liveCaseBundleRef.current?.workingDraftId ?? null,
          openVersion: uiRef.current.open?.v ?? null,
        };
        const previewRefs = {
          stagedFinancialSeqRef,
          personaEpochRef,
          uiRef,
          liveCaseBundleRef,
        };
        try {
          const fin = await postFinancialCalculate(caseId, body);
          if (!shouldApplyWorkspaceFinancialPreview(previewCtx, previewRefs)) return;
          setLiveCaseBundle((b) => (b ? { ...b, financial: fin as Record<string, unknown> } : b));
        } catch {
          if (shouldApplyWorkspaceFinancialPreview(previewCtx, previewRefs)) {
            setLiveCaseBundle((b) => (b ? { ...b, financial: null } : b));
          }
        }
      },
      saveResourceChanges: async (_work: WorkCopy) => {
        /* assigned below */
      },
    } as LiveCaseActions;
    actions.saveResourceChanges = async (work: WorkCopy) => {
      if (!liveResourcesDirty(work, uiRef.current.persistedResourceSig)) {
        toast('No unsaved resource changes — use Save draft when Additional Costs are pending');
        return;
      }
      await actions.saveWorkspaceDraft(work, { includeAdditionalCosts: false });
    };
    return actions;
  }, [
      compareScenariosApi,
      db.cases,
      liveCaseBundle?.draftRevision,
      openCaseHydrated,
      refreshScenariosForCase,
      setUi,
      toast,
      ui.open?.id,
      ui.work,
      activeSessionEmail,
      sessionUserId,
      ask,
      refreshInbox,
    ],
  );

  const signOut = useCallback(async () => {
    await logout();
    window.location.reload();
  }, []);

  const switchDevPersonaLive = useCallback(
    async (email: string) => {
      const normalized = normalizePersonaEmail(email);
      const currentEmail = (activeSessionEmail ?? '').trim().toLowerCase();
      if (normalized === currentEmail) return;
      const persona = LOCAL_DEV_PERSONAS.find((p) => p.email.toLowerCase() === normalized);
      const uid = personaUidForEmail(normalized);
      if (!persona || !uid) {
        toast('Identity switch failed: unknown development persona');
        throw new Error('unknown persona');
      }

      try {
        sessionBootstrapRef.current += 1;

        const result = await switchDevPersona(email);
        // Active persona is confirmed by POST /auth/persona (same response sets the session cookie).
        const nextEmail = result.email;
        if (nextEmail !== normalized) {
          throw new Error('Backend did not confirm the selected development persona');
        }
        const sessionUid = personaUidForEmail(nextEmail);
        if (!sessionUid || sessionUid !== uid) {
          throw new Error('Selected persona is not mapped in the Live Mode roster');
        }

        let nextUserId = result.user_id;
        const session = await fetchSession().catch(() => null);
        const fromSession = session ? activePersonaFromSession(session) : null;
        if (fromSession) {
          if (fromSession.user_id === result.user_id && fromSession.email === nextEmail) {
            nextUserId = fromSession.user_id;
          } else if (fromSession.user_id !== result.user_id) {
            throw new Error(
              `Session user_id still reflects a different persona after switch (${fromSession.email}). Sign out and sign in again.`,
            );
          }
          // Email mismatch on GET with matching user_id: trust POST (cookie may lag one read).
        }
        if (result.actor_user_id) setActorUserId(result.actor_user_id);

        const nextEpoch = personaEpochRef.current + 1;
        personaEpochRef.current = nextEpoch;

        setLiveCaseLoading(false);
        setLiveCaseBundle(null);
        setLiveScenarioCatalog(null);
        setLiveScenarioCatalogCaseId(null);
        setLiveCaseHydrateError(null);
        compareInFlightRef.current = null;
        compareFailedAtRef.current.clear();
        compareErrorToastedRef.current.clear();
        oppIndexRef.current = new Map();

        applyActivePersona(nextEmail, nextUserId, result.actor_user_id ?? actorUserId);
        setLivePersonaEpoch(nextEpoch);

        const adminAreasAfterSwitch = await reloadAdminAccess();

        setUiState((prev) => {
          const page = prev.page === 'admin' && !adminAreasAfterSwitch.length ? 'cases' : prev.page;
          return {
            ...prev,
            uid,
            page,
            menu: null,
            open: null,
            work: null,
            dirty: false,
            persistedResourceSig: null,
            persistedBenchSig: null,
            navStack: [],
            adm: null,
            f: defaultFilters(),
            pg: 0,
            scenarioOpen: null,
            scenarioStagingWork: null,
            additionalDraft: null,
            overlayExpanded: false,
            caseScrollAnchor: 0,
            scenarioCompare: null,
            appliedScenario: null,
            scenarioShown: null,
            clientCardId: null,
            dialog: null,
          };
        });

        await reloadDashboard();
        await syncSessionFinancial(nextEmail);
        await refreshLiveCola();
        await refreshInbox(nextEpoch, nextUserId);

        toast(`Switched to ${persona.name} · ${persona.role}`);
      } catch (e) {
        try {
          const recovery = await fetchSession();
          if (recovery.email) {
            const active = activePersonaFromSession(recovery);
            if (active) applyActivePersona(active.email, active.user_id, recovery.actor_user_id ?? null);
          }
        } catch {
          /* keep prior UI aligned with last known good session */
        }
        toast(`Identity switch failed: ${liveApiErrorMessage(e)}`);
        throw e;
      }
    },
    [
      activeSessionEmail,
      actorUserId,
      applyActivePersona,
      refreshLiveCola,
      reloadAdminAccess,
      reloadDashboard,
      stalePersona,
      syncSessionFinancial,
      toast,
    ],
  );

  const value = useMemo<AppDataContextValue>(
    () => ({
      mode: 'live',
      db,
      ui,
      user,
      persist,
      setUi,
      setDb,
      toast,
      resetAll,
      openCase,
      closeCase,
      pushNav,
      deckBack,
      ask,
      resolveDialog,
      liveSessionEmail: activeSessionEmail,
      liveSessionUserId: sessionUserId,
      markNotificationRead,
      liveCaseBundle,
      liveScenarioCatalog:
        liveScenarioCatalogCaseId && ui.open?.id === liveScenarioCatalogCaseId
          ? liveScenarioCatalog
          : null,
      liveScenarioCatalogCaseId,
      liveCaseLoading,
      liveCaseHydrateError,
      liveActions,
      signOut,
      switchDevPersona: switchDevPersonaLive,
      livePersonaEpoch,
      liveAdminAreas,
      refreshLiveCola,
    }),
    [
      db,
      ui,
      user,
      persist,
      setUi,
      setDb,
      toast,
      resetAll,
      openCase,
      closeCase,
      pushNav,
      deckBack,
      ask,
      resolveDialog,
      activeSessionEmail,
      sessionUserId,
      markNotificationRead,
      liveCaseBundle,
      liveScenarioCatalog,
      liveScenarioCatalogCaseId,
      liveCaseLoading,
      liveCaseHydrateError,
      liveActions,
      signOut,
      switchDevPersonaLive,
      livePersonaEpoch,
      liveAdminAreas,
      refreshLiveCola,
    ],
  );

  if (loading) {
    return (
      <main id="main">
        <div className="note i" role="status">
          Loading pricing cases from FastAPI…
        </div>
      </main>
    );
  }

  if (bootstrapError) {
    return (
      <main id="main">
        <div className="note e" role="alert">
          {bootstrapError}
        </div>
      </main>
    );
  }

  return <AppDataProvider value={value}>{children}</AppDataProvider>;
}