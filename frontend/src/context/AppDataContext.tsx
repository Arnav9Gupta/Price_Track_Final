import { createContext, useContext, type ReactNode } from 'react';
import type { AppDatabase, OdcRow, UiState, WorkCopy } from '../domain/types';
import type { DemoUser } from '../domain/types';
import { findCase, openCaseWork, viewVersion } from '../preview/previewActions';

export type AppDataMode = 'preview' | 'live';

export type LiveScenarioState = {
  headers: import('../live/apiTypes').ApiScenarioHeader[];
  viewsById: Record<string, import('../live/apiTypes').ApiScenarioView>;
  compare: import('../live/apiTypes').ApiScenarioComparison | null;
  compareKey: string | null;
  /** Step 6E engine preview for working draft (from GET compare current×current). */
  currentDraftEnginePreview: Record<string, unknown> | null;
};

export type LiveCaseBundle = {
  draftRevision: string | null;
  draftStatus: string | null;
  resourcesWritable: boolean | null;
  effectiveRatesWritable: boolean | null;
  reopenPermitted: boolean | null;
  reopenBlockReason: string | null;
  financial: Record<string, unknown> | null;
  /** Persisted summary (GET financial-summary); drives Saved Calculation only. */
  savedFinancial: Record<string, unknown> | null;
  draftSavedAt: string | null;
  savedRevision: string | null;
  approvalReadiness: Record<string, unknown> | null;
  approvalHistory: unknown[] | null;
  approvalDetail?: Record<string, unknown> | null;
  approvalDetailsByVersion?: Record<string, unknown> | null;
  openVersionNumber?: number | null;
  activeWorkingVersionNumber?: number | null;
  logicalWorkingVersionNumber?: number | null;
  latestCapturedVersionNumber?: number | null;
  latestCapturedVersionStatus?: string | null;
  approvedQuotes?: Record<string, unknown> | null;
  caseEvents?: Record<string, unknown>[] | null;
  pendingApprovalRequestId?: string | null;
  agreementStatus: Record<string, unknown> | null;
  versions: unknown[];
  scenarios: LiveScenarioState | null;
  renewalReview?: import('../live/liveRenewalReviewState').RenewalReviewApi | null;
  /** PT5B catalog rows from GET /draft/additional-costs (includes cost_type_id per line). */
  additionalCostCatalog?: import('../live/apiTypes').ApiAdditionalCost[] | null;
  /** Active working draft id (GET draft/revision). Used to scope scenario catalog rows. */
  workingDraftId?: string | null;
  /** Working draft hours_per_month (GET draft/revision); drives utilization hour columns. */
  hoursPerMonth?: number | null;
};

export type LiveCaseWorkspaceSaveOpts = {
  includeAdditionalCosts: boolean;
};

export type LiveCaseActions = {
  saveDraft: () => Promise<void>;
  /** Main Live Save draft — persists dirty resources and/or Additional Costs (never the revision capture). */
  saveWorkspaceDraft: (work: WorkCopy, opts: LiveCaseWorkspaceSaveOpts) => Promise<void>;
  loadHistoricalVersion: (versionNumber: number) => Promise<void>;
  createPricingRevision: (sourceVersionNumber: number) => Promise<void>;
  syncVersionApproval: (versionNumber: number) => Promise<void>;
  saveResourceChanges: (work: WorkCopy) => Promise<void>;
  saveAdditionalCosts: (staged: OdcRow[]) => Promise<void>;
  deleteResourceRow: (resourceId: string) => Promise<void>;
  reloadOpenCase: () => Promise<void>;
  submitForApproval: () => Promise<void>;
  recordApprovalDecision: (decision: 'Approved' | 'Returned', reason?: string) => Promise<void>;
  recordClientResponse: () => Promise<void>;
  finalizeAgreement: () => Promise<void>;
  refreshScenarios: () => Promise<void>;
  saveScenarioCapture: (staging: WorkCopy, committedBaseline?: WorkCopy) => Promise<void>;
  applyScenarioApi: (scenarioId: string, revision: string, scenarioLabel: string) => Promise<void>;
  deleteScenarioApi: (scenarioId: string, revision: string) => Promise<void>;
  compareScenariosApi: (fromKey: string, toKey: string) => Promise<void>;
  reconcileStagedFinancial?: (work: WorkCopy) => Promise<void>;
};

export type AppDataContextValue = {
  mode: AppDataMode;
  db: AppDatabase;
  ui: UiState;
  user: DemoUser;
  persist: () => void;
  setUi: (patch: Partial<UiState> | ((prev: UiState) => Partial<UiState>)) => void;
  setDb: (fn: (db: AppDatabase) => AppDatabase) => void;
  toast: (msg: string, action?: { label: string; onClick: () => void }) => void;
  resetAll: () => void;
  openCase: (id: string, anchor?: string) => void;
  closeCase: () => void;
  pushNav: () => void;
  deckBack: () => void;
  ask: (
    title: string,
    message: string,
    buttons: { label: string; value: string; className?: string }[],
  ) => Promise<string>;
  resolveDialog: (value: string) => void;
  liveSessionEmail?: string | null;
  liveSessionUserId?: string | null;
  markNotificationRead?: (id: string) => Promise<void>;
  liveCaseBundle?: LiveCaseBundle | null;
  /** Authoritative scenario catalog for the open case (decoupled from pricingCase.vs). */
  liveScenarioCatalog?: LiveScenarioState | null;
  liveScenarioCatalogCaseId?: string | null;
  liveCaseLoading?: boolean;
  /** Set when GET hydration fails so the overlay does not keep empty stub rows. */
  liveCaseHydrateError?: string | null;
  liveActions?: LiveCaseActions;
  signOut?: () => Promise<void>;
  switchDevPersona?: (email: string) => Promise<void>;
  /** Bumps on each successful Live persona switch — remount identity-bound UI. */
  livePersonaEpoch?: number;
  /** When set (live), Administration gear is shown; empty hides it. */
  liveAdminAreas?: string[];
  refreshLiveCola?: () => Promise<void>;
};

const AppDataContext = createContext<AppDataContextValue | null>(null);

export function AppDataProvider({ value, children }: { value: AppDataContextValue; children: ReactNode }) {
  return <AppDataContext.Provider value={value}>{children}</AppDataContext.Provider>;
}

export function useAppData() {
  const ctx = useContext(AppDataContext);
  if (!ctx) throw new Error('useAppData requires AppDataProvider');
  return ctx;
}

export function useAppDataOptional() {
  return useContext(AppDataContext);
}

export function useOpenCase() {
  const { db, ui } = useAppData();
  if (!ui.open) return null;
  const c = findCase(db, ui.open.id);
  if (!c) return null;
  return { case: c, version: viewVersion(c, ui.open) };
}

export { openCaseWork };