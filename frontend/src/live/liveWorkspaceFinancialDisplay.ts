import { costOk, revOk } from '../domain/permissions';
import type { AppDataMode } from '../context/AppDataContext';
import type { AppDatabase, DemoUser } from '../domain/types';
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
  blockers: string[];
  permissionBlocked: boolean;
  revenueLabel: string;
  costLabel: string;
  cmLabel: string;
};

function permissionBlocked(fin: LiveFinancialView | null): boolean {
  return Boolean(fin?.blockers.some((b) => /financial permission/i.test(b)));
}

function hasAuthoritativeTotals(fin: LiveFinancialView | null): boolean {
  if (!fin) return false;
  return (
    fin.provisionalCost != null ||
    fin.totalCost != null ||
    fin.provisionalRevenue != null ||
    fin.totalRevenue != null ||
    fin.provisionalCm != null ||
    fin.cm != null
  );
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
      blockers: fin?.blockers ?? [],
      permissionBlocked: true,
      revenueLabel: revenueVisible ? 'Unavailable' : 'Restricted',
      costLabel: 'Restricted',
      cmLabel: 'Restricted',
    };
  }

  if (!fin || !hasAuthoritativeTotals(fin) || fin.status === 'blocked') {
    const blocked = Boolean(fin && (fin.status === 'blocked' || fin.blockers.length));
    const label = blocked ? 'Unavailable' : 'Unavailable';
    return {
      source: blocked ? 'blocked' : 'unavailable',
      revenue: null,
      cost: null,
      cm: null,
      onshoreCost: null,
      offshoreCost: null,
      benchCost: null,
      benchBaseCost: null,
      chargeableUnusedCost: null,
      additionalCost: null,
      blockers: fin?.blockers ?? [],
      permissionBlocked: false,
      revenueLabel: label,
      costLabel: label,
      cmLabel: label,
    };
  }

  const revenue = fin.provisionalRevenue ?? fin.totalRevenue;
  const cost = fin.provisionalCost ?? fin.totalCost;
  const cm = fin.provisionalCm ?? fin.cm;
  return {
    source,
    revenue,
    cost,
    cm,
    onshoreCost: fin.onshoreResourceCost,
    offshoreCost: fin.offshoreResourceCost,
    benchCost: fin.benchCost,
    benchBaseCost: fin.benchBaseCost,
    chargeableUnusedCost: fin.chargeableUnusedCost,
    additionalCost: fin.savedAdditionalCost,
    blockers: fin.blockers,
    permissionBlocked: false,
    revenueLabel: revenueVisible ? formatLiveMoney(revenue) : 'Restricted',
    costLabel: costVisible ? formatLiveMoney(cost) : 'Restricted',
    cmLabel: costVisible ? formatLiveCm(cm) : 'Restricted',
  };
}
