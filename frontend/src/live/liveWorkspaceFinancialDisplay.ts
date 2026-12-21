import { costOk, revOk } from '../domain/permissions';
import type { AppDataMode } from '../context/AppDataContext';
import type { AppDatabase, DemoUser } from '../domain/types';
import {
  calculationBlocked,
  hasCompleteProvisionalTotals,
  officialQuoteBlocked,
  provisionalCalculationDisplayable,
} from './liveFinancialAvailability';
import { formatLiveCm, formatLiveMoney, parseLiveFinancial, type LiveFinancialView } from './liveFinancial';

export type LiveFinancialDisplaySource =
  | 'workspace_preview'
  | 'historical'
  | 'restricted'
  | 'blocked'
  | 'unavailable';

export type LiveWorkspaceFinancialDisplay = {
  source: LiveFinancialDisplaySource;
  revenue: number | null;
  cost: number | null;
  cm: number | null;
  onshoreCost: number | null;
  offshoreCost: number | null;
  benchCost: number | null;
  benchBaseCost: number | null;
  chargeableUnusedCost: number | null;
  additionalCost: number | null;
  calculationBlockers: string[];
  quoteBlockers: string[];
  officialQuoteBlocked: boolean;
  blockers: string[];
  permissionBlocked: boolean;
  revenueLabel: string;
  costLabel: string;
  cmLabel: string;
};

function permissionBlocked(fin: LiveFinancialView | null): boolean {
  return Boolean(fin?.blockers.some((b) => /financial permission/i.test(b)));
}

function provisionalFields(fin: LiveFinancialView) {
  return {
    revenue: fin.provisionalRevenue,
    cost: fin.provisionalCost,
    cm: fin.provisionalCm,
    onshoreCost: fin.onshoreResourceCost,
    offshoreCost: fin.offshoreResourceCost,
    benchCost: fin.benchCost,
    benchBaseCost: fin.benchBaseCost,
    chargeableUnusedCost: fin.chargeableUnusedCost,
    additionalCost: fin.savedAdditionalCost,
  };
}

function displayFromProvisional(
  fin: LiveFinancialView,
  source: LiveFinancialDisplaySource,
  costVisible: boolean,
  revenueVisible: boolean,
): LiveWorkspaceFinancialDisplay {
  const fields = provisionalFields(fin);
  return {
    source,
    ...fields,
    calculationBlockers: fin.blockers,
    quoteBlockers: fin.quoteBlockers,
    officialQuoteBlocked: officialQuoteBlocked(fin),
    blockers: fin.blockers,
    permissionBlocked: false,
    revenueLabel: revenueVisible ? formatLiveMoney(fields.revenue) : 'Restricted',
    costLabel: costVisible ? formatLiveMoney(fields.cost) : 'Restricted',
    cmLabel: costVisible ? formatLiveCm(fields.cm) : 'Restricted',
  };
}

export function resolveLiveWorkspaceFinancialDisplay(input: {
  mode: AppDataMode;
  user: DemoUser;
  db: AppDatabase;
  apiFinancial?: Record<string, unknown> | null;
  viewingHistorical?: boolean;
}): LiveWorkspaceFinancialDisplay | null {
  if (input.mode !== 'live') return null;
  const costVisible = costOk(input.user, input.db, input.mode);
  const revenueVisible = revOk(input.user, input.db, input.mode);
  const fin = parseLiveFinancial(input.apiFinancial ?? null);
  const source: LiveFinancialDisplaySource = input.viewingHistorical ? 'historical' : 'workspace_preview';
  const perm = permissionBlocked(fin) || (!costVisible && !revenueVisible);

  if (perm) {
    return {
      source: 'restricted',
      revenue: null,
      cost: null,
      cm: null,
      onshoreCost: null,
      offshoreCost: null,
      benchCost: null,
      benchBaseCost: null,
      chargeableUnusedCost: null,
      additionalCost: null,
      calculationBlockers: fin?.blockers ?? [],
      quoteBlockers: fin?.quoteBlockers ?? [],
      officialQuoteBlocked: fin ? officialQuoteBlocked(fin) : false,
      blockers: fin?.blockers ?? [],
      permissionBlocked: true,
      revenueLabel: revenueVisible ? 'Unavailable' : 'Restricted',
      costLabel: 'Restricted',
      cmLabel: 'Restricted',
    };
  }

  if (!fin) {
    return {
      source: 'unavailable',
      revenue: null,
      cost: null,
      cm: null,
      onshoreCost: null,
      offshoreCost: null,
      benchCost: null,
      benchBaseCost: null,
      chargeableUnusedCost: null,
      additionalCost: null,
      calculationBlockers: [],
      quoteBlockers: [],
      officialQuoteBlocked: false,
      blockers: [],
      permissionBlocked: false,
      revenueLabel: 'Unavailable',
      costLabel: 'Unavailable',
      cmLabel: 'Unavailable',
    };
  }

  if (provisionalCalculationDisplayable(fin)) {
    return displayFromProvisional(fin, source, costVisible, revenueVisible);
  }

  const calcBlocked = calculationBlocked(fin);
  const incomplete = !hasCompleteProvisionalTotals(fin);
  const label = 'Unavailable';
  return {
    source: calcBlocked ? 'blocked' : 'unavailable',
    revenue: null,
    cost: null,
    cm: null,
    onshoreCost: null,
    offshoreCost: null,
    benchCost: null,
    benchBaseCost: null,
    chargeableUnusedCost: null,
    additionalCost: null,
    calculationBlockers: fin.blockers,
    quoteBlockers: fin.quoteBlockers,
    officialQuoteBlocked: officialQuoteBlocked(fin),
    blockers: fin.blockers,
    permissionBlocked: false,
    revenueLabel: incomplete || calcBlocked ? label : label,
    costLabel: label,
    cmLabel: label,
  };
}