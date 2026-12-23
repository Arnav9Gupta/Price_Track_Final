export type UserClass = 'est' | 'cp' | 'rev' | 'gov' | 'hr';

export type DemoUser = {
  id: string;
  name: string;
  role: string;
  cls: UserClass;
  cost: boolean;
};

export type ResourceRow = {
  id: string;
  cat: string;
  role: string;
  exp: string;
  ppl: string | number;
  mo: string | number;
  bill: string | number;
  notes?: string;
  covered?: string;
  location?: string;
  source?: string;
  /** ISO 4217 code from API (e.g. USD); preserved for master-sourced rows. */
  rateCurrency?: string;
  roleLabel?: string;
  missingLocation?: boolean;
  hrValidated?: boolean;
  rateSnapshot?: { cost?: number; price?: number; v?: Record<string, number>; originalCost?: number };
  /** Original saved cost baseline for saved-version comparison (not master reference). */
  originalSavedCost?: number;
  /** Both effective $/hr columns were present on the last API hydration (SQL-confirmed). */
  serverEffectiveRatesPersisted?: boolean;
  rateKey?: string;
  scenarioPinnedRate?: boolean;
  demoRateOverride?: boolean;
  demoRateInputs?: { cost?: number | null; price?: number | null };
  /** Live controlled hourly-rate text while editing (preserves empty/partial input). */
  demoRateInputText?: { cost?: string; price?: string };
  /** Live Pricing Master async lookup (authoritative API). */
  masterCostLookupSeq?: number;
  masterCostLookupState?: 'idle' | 'loading' | 'resolved' | 'missing' | 'error';
  masterCostLookupError?: string;
};

export type OdcRow = {
  item: string;
  quantity: string | number;
  unitCost: string | number;
  months: string | number;
  notes: string;
  category?: string;
  /** PT5B catalog cost_type_id from GET /draft/additional-costs (Live Mode save). */
  costTypeId?: string;
};

export type Version = {
  n: number;
  state: string;
  on: ResourceRow[];
  off: ResourceRow[];
  bench: number | string;
  by: string;
  ts: string;
  savedSig: string | null;
  savedRes: SavedResult | null;
  odc?: OdcRow[];
  legacyODC?: boolean;
  legacyAdditionalCost?: number;
  scenarios?: ScenarioEntry[];
  scenarioBase?: ScenarioEntry | null;
  /** Live: historical incomplete Base reclassified to LegacyBase in SQL. */
  scenarioLegacyBase?: ScenarioEntry | null;
  /** Preview: user removed synthetic base. Live: unset when FastAPI returns no Base row. */
  baseScenarioDeleted?: boolean;
  /** Live: no Base scenario in SQL (historical case or not yet captured). */
  baseScenarioMissing?: boolean;
  /** Live API: Base vs legacy incomplete Base snapshot (read-only, non-blocking for new capture). */
  baseScenarioKind?: 'Base' | 'LegacyBase';
  scenarioNext?: number;
  discount?: number;
  colaSnapshot?: { pct?: number | null; region?: string } | null;
  gm?: number | null;
  gmSource?: string;
  lifecycle?: string;
  mandatoryCola?: boolean;
  colaAppliedAt?: string;
  colaReviewNotified?: boolean;
  renewal?: {
    decision?: string;
    appliedPct?: number | null;
    appliedAt?: string;
    review?: string;
    exception?: {
      status?: string;
      requestedBy?: string;
      requestedAt?: string;
      version?: number;
      approver?: string;
      decidedBy?: string;
      decidedAt?: string;
    } | null;
  };
  approvalSnapshot?: ApprovalRoute | null;
};

export type SavedResult = {
  cost: number | null;
  rev: number | null;
  cm: number | null;
  ts: string;
  odc?: number | null;
  odcIncomplete?: boolean;
};

export type CaseEvent = {
  ts: string;
  who: string;
  type: string;
  txt: string;
  v?: string;
};

export type PricingCase = {
  id: string;
  /** User-facing Case ID (e.g. PT-0001). Live Mode: from SQL case_display_id; Preview: same as id. */
  displayId?: string;
  opp: string;
  oppId: string;
  prop: string;
  acc: string;
  bu: string;
  cap: string;
  model: string;
  cur: string;
  stage: string;
  est: string;
  cp: string;
  bur: string;
  src: number | null;
  status: string;
  oppType?: string;
  /** Live Mode: raw Salesforce [Opportunity Type] before Rate Card mapping. */
  sourceOpportunityType?: string;
  /** Live Mode: true when [Opportunity Type] is missing or not in the verified map. */
  rateCardUnmapped?: boolean;
  region?: string | null;
  type?: string;
  stageSince?: string;
  sow?: number;
  actual?: number;
  hrStatus?: string;
  clientRateCard?: boolean;
  expectedCloseDate?: string;
  contractEndDate?: string;
  renewalAlertKeys?: string[];
  utilizationAlerts?: string[];
  hrSelected?: string;
  contractTerm?: string;
  owner?: string;
  vs: Version[];
  ev: CaseEvent[];
  quote: number | null | 'rev';
  route: ApprovalRoute | null;
  fin?: string | null;
  exec?: string | null;
  hr?: HrRequest | null;
  hrRequests?: HrPriceRequest[];
  negotiations?: { text: string; discount: number; by: string; ts: string; version: number }[];
};

export type HrPriceRequest = {
  id: string;
  rowId: string;
  version: number;
  side: 'Onshore' | 'Offshore';
  category: string;
  role: string;
  experience: string;
  location: string;
  status: string;
  by: string;
  ts: string;
  responses: Record<string, { cost: number; price?: number | null; note: string; ts: string }>;
  validation?: { by: string; responseBy: string; ts: string };
  /** Assigned HR SPOC display name (Preview); Live uses backend assigned_hr_user_id. */
  assignedTo?: string;
};

export type ApprovalRoute = {
  pol: string;
  snap: string;
  steps: { role: string; who: string; dec?: { d: string; reason: string; ts: string } | null }[];
  ver?: number;
  policyKind?: string;
  amount?: number | null;
  gm?: number | null;
  external?: string | null;
};

export type HrRequest = {
  assigned: string[];
  req: { role: string; exp: string; skill: string; loc: string };
  resp: Record<string, { rate: number; assump: string; ts: string } | null>;
};

export type Notification = {
  id: string;
  to: string;
  txt: string;
  caseId: string;
  anchor: string;
  ts: string;
  read: boolean;
  versionId?: string;
  eventType?: string;
};

export type ScenarioEntry = {
  scenarioId?: number;
  /** FastAPI scenario UUID (Live Mode). */
  apiScenarioId?: string;
  /** Scenario content revision hash from GET view (Live Save/Apply/Delete). */
  revision?: string;
  scenarioName?: string;
  stale?: boolean;
  financialBlockers?: string[];
  inputs: ScenarioInputs;
  result: ScenarioResult;
  created: string;
};

export type ScenarioInputs = {
  on: ResourceRow[];
  off: ResourceRow[];
  bench: string | number;
  odc: OdcRow[];
  legacyODC: boolean;
  legacyAdditionalCost?: number;
  discount: number;
  colaSnapshot?: { pct?: number | null } | null;
  gm: number | null;
  gmSource: string;
  /** Captured pt.scenario_result.hours_per_month — not the current working draft. */
  hoursPerMonth?: number | null;
};

export type ScenarioResult = {
  cost: number | null;
  rev: number | null;
  cm: number | null;
  gm: number | null;
};

export type AppDatabase = {
  cases: PricingCase[];
  notifs: Notification[];
  costPerm: Record<string, boolean>;
  policy: { v: number; cm: number; finance?: number; ceo?: number };
  adminLog: string[];
  importLog: string[];
  cola?: { region: string; pct: number | null; by: string; effective: string; annual: string }[];
  costMaster?: Record<string, { cost: number; price?: number; by: string; ts: string }>;
  /** True after Live hydrate when pt.master_cost_rate returned configured rows (disables prototype CTC fallback). */
  costMasterConfigured?: boolean;
};

export type Filters = {
  q: string;
  status: string;
  acc: string;
  bu: string;
  cap: string;
  model: string;
  asg: string;
  oppType: string;
  kpi: number;
};

export type UiState = {
  uid: string;
  page: 'cases' | 'admin' | 'opportunities';
  f: Filters;
  view: 'cards' | 'table';
  pg: number;
  sortBy: 'updated' | 'name' | 'account' | 'est' | 'status' | 'age';
  fpane: boolean;
  apane: boolean;
  menu: null | 'bell' | 'prof';
  open: null | { id: string; v: number; an?: string };
  adm: string | null;
  noteOpen: string | null;
  selRow: string | null;
  dirty: boolean;
  /** Live Mode — last persisted onshore/offshore row snapshot (resource domain only). */
  persistedResourceSig: string | null;
  /** Live Mode — last persisted bench loading assumption (percent UI value). */
  persistedBenchSig: string | null;
  /** Server baseline captured at hydration — never patched from unsaved workspace edits. */
  serverResourceBaselineSig: string | null;
  /** Preserved editable working draft while viewing a historical pricing version. */
  liveWorkingStash: {
    work: WorkCopy;
    persistedResourceSig: string | null;
    persistedBenchSig: string | null;
    additionalDraft: OdcRow[] | null;
  } | null;
  historicalVersionWork: WorkCopy | null;
  /** Captured pricing_version.hours_per_month for historical V{n} resource hour displays. */
  historicalVersionHoursPerMonth: number | null;
  historicalVersionFinancial: Record<string, unknown> | null;
  work: WorkCopy | null;
  /** Simulator-only edits that do not change Working Draft until Apply (Live Mode). */
  scenarioStagingWork: WorkCopy | null;
  additionalDraft: OdcRow[] | null;
  additionalExpanded: boolean;
  scenarioOpen: null | { caseId: string; scroll?: number };
  scenarioShown: null | { caseId: string; version: number; index: number };
  scenarioCompare: null | { caseId: string; version: number; from: string; to: string };
  appliedScenario: null | { caseId: string; version: number; id: string | number };
  summaryCollapsed: boolean;
  financialSummaryCollapsed: boolean;
  checksCollapsed: boolean;
  filterOpen: Record<string, boolean>;
  navStack: NavEntry[];
  masterSide?: 'Onshore' | 'Offshore';
  csvPreview: string | null;
  overlayExpanded: boolean;
  undoRow: null | { side: 'Onshore' | 'Offshore'; index: number; row: ResourceRow };
  clientCardId: string | null;
  dialog: null | {
    title: string;
    message: string;
    buttons: { label: string; value: string; className?: string }[];
  };
  caseScrollAnchor: number;
};

export type NavEntry = {
  page: UiState['page'];
  adm: string | null;
  open: UiState['open'];
  overlayExpanded: boolean;
  anchor: number;
};

export type WorkCopy = {
  on: ResourceRow[];
  off: ResourceRow[];
  bench: string | number;
  odc: OdcRow[];
  legacyODC: boolean;
  legacyAdditionalCost: number;
  /** Snapshot-only: authoritative hours_per_month for this work copy (not persisted on save). */
  capturedHoursPerMonth?: number | null;
};