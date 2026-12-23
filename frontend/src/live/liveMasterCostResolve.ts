import type { AppDataMode } from '../context/AppDataContext';
import type { ResourceRow } from '../domain/types';
import { normalizeLiveExperience } from './liveResourceOptions';
import { fetchMasterCostRate, liveApiErrorMessage } from '../services/liveApiAdapter';

export type MasterCostLookupState = 'idle' | 'loading' | 'resolved' | 'missing' | 'error';

const CLASS_FIELDS = new Set(['cat', 'role', 'exp']);

export function isLiveDatabaseControlledCost(mode: AppDataMode): boolean {
  return mode === 'live';
}

export function resourceClassificationKey(
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
): string | null {
  const cat = row.cat.trim();
  const role = (row.role || row.roleLabel || '').trim();
  const exp = normalizeLiveExperience(String(row.exp || ''));
  if (!cat || !role || !exp) return null;
  return `${side}|${cat}|${role}|${exp}`;
}

export function clearLiveMasterCostOnClassificationChange(row: ResourceRow): ResourceRow {
  const snap = row.rateSnapshot ? { ...row.rateSnapshot } : undefined;
  if (snap) {
    delete snap.cost;
    row.rateSnapshot = Object.keys(snap).length ? snap : undefined;
  }
  return {
    ...row,
    demoRateOverride: false,
    demoRateInputs: row.demoRateInputs
      ? { ...row.demoRateInputs, cost: null }
      : row.demoRateInputs,
    demoRateInputText: row.demoRateInputText
      ? { ...row.demoRateInputText, cost: '' }
      : row.demoRateInputText,
    scenarioPinnedRate: false,
    source: undefined,
    masterCostLookupState: 'idle' as MasterCostLookupState,
    masterCostLookupError: undefined,
  };
}

export function beginLiveMasterCostLookup(row: ResourceRow): ResourceRow {
  const seq = (row.masterCostLookupSeq ?? 0) + 1;
  return {
    ...row,
    masterCostLookupSeq: seq,
    masterCostLookupState: 'loading',
    masterCostLookupError: undefined,
  };
}

export type LiveMasterCostLookupTarget = {
  caseId: string;
  side: 'Onshore' | 'Offshore';
  rowId: string;
  classificationKey: string;
  seq: number;
  personaEpoch: number;
};

export type LiveMasterCostLookupResult =
  | { kind: 'resolved'; cost: number; suggestedPrice?: number | null }
  | { kind: 'missing'; message: string }
  | { kind: 'error'; message: string }
  | { kind: 'stale' };

function parseCostResponse(body: unknown): { cost: number; price: number | null } | null {
  if (!body || typeof body !== 'object') return null;
  const o = body as Record<string, unknown>;
  const cost = Number(o.cost_per_hour);
  const price = o.price_per_hour != null ? Number(o.price_per_hour) : null;
  if (!Number.isFinite(cost)) return null;
  return { cost, price: price != null && Number.isFinite(price) ? price : null };
}

export async function fetchAuthoritativeMasterCost(
  caseId: string,
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
): Promise<LiveMasterCostLookupResult> {
  const cat = row.cat.trim();
  const role = (row.role || row.roleLabel || '').trim();
  const exp = normalizeLiveExperience(String(row.exp || ''));
  if (!cat || !role || !exp) return { kind: 'stale' };
  try {
    const body = await fetchMasterCostRate(caseId, {
      delivery_side: side,
      category_snapshot: cat,
      role_ref: role,
      experience_snapshot: exp,
    });
    const parsed = parseCostResponse(body);
    if (!parsed) {
      return {
        kind: 'missing',
        message: 'No Pricing Master cost rate for this category · role · experience combination',
      };
    }
    return { kind: 'resolved', cost: parsed.cost, suggestedPrice: parsed.price };
  } catch (e) {
    const msg = liveApiErrorMessage(e);
    if (msg.includes('No Pricing Master') || msg.includes('Multiple Pricing Master')) {
      return { kind: 'missing', message: msg };
    }
    return {
      kind: 'error',
      message: msg || 'Pricing Master cost lookup failed',
    };
  }
}

export function applyLiveMasterCostLookupResult(
  row: ResourceRow,
  target: LiveMasterCostLookupTarget,
  current: {
    caseId: string;
    personaEpoch: number;
    side: 'Onshore' | 'Offshore';
    rowId: string;
    classificationKey: string | null;
    seq: number;
  },
  result: LiveMasterCostLookupResult,
): ResourceRow | null {
  if (
    current.caseId !== target.caseId ||
    current.personaEpoch !== target.personaEpoch ||
    current.side !== target.side ||
    current.rowId !== target.rowId ||
    current.seq !== target.seq ||
    current.classificationKey !== target.classificationKey
  ) {
    return null;
  }
  if (result.kind === 'stale') return null;

  if (result.kind === 'resolved') {
    const snap = { ...(row.rateSnapshot ?? {}), cost: result.cost };
    if (
      result.suggestedPrice != null &&
      Number.isFinite(result.suggestedPrice) &&
      (row.rateSnapshot?.price == null || row.demoRateInputs?.price == null)
    ) {
      snap.price = result.suggestedPrice;
    }
    return {
      ...row,
      rateSnapshot: snap,
      rateCurrency: row.rateCurrency ?? 'USD',
      source: 'Pricing Master',
      masterCostLookupState: 'resolved',
      masterCostLookupError: undefined,
      serverEffectiveRatesPersisted: false,
    };
  }

  if (result.kind === 'missing') {
    const snap = row.rateSnapshot ? { ...row.rateSnapshot } : undefined;
    if (snap) {
      delete snap.cost;
      row.rateSnapshot = Object.keys(snap).length ? snap : undefined;
    }
    return {
      ...row,
      rateSnapshot: snap,
      masterCostLookupState: 'missing',
      masterCostLookupError: result.message,
      serverEffectiveRatesPersisted: false,
    };
  }

  return {
    ...row,
    masterCostLookupState: 'error',
    masterCostLookupError: result.message,
    serverEffectiveRatesPersisted: false,
  };
}

export function prepareRowForLiveClassificationEdit(
  side: 'Onshore' | 'Offshore',
  row: ResourceRow,
  field: string,
): ResourceRow {
  if (!CLASS_FIELDS.has(field)) return row;
  let next = { ...row };
  if (field === 'cat') {
    next = clearLiveMasterCostOnClassificationChange({
      ...next,
      role: '',
      exp: '',
      roleLabel: '',
    });
  } else if (field === 'role') {
    next = clearLiveMasterCostOnClassificationChange({ ...next, exp: '' });
  } else if (field === 'exp') {
    next = clearLiveMasterCostOnClassificationChange(next);
  }
  const key = resourceClassificationKey(side, next);
  if (!key) return next;
  return beginLiveMasterCostLookup(next);
}

export function liveResourceCostBlocksPersistence(row: ResourceRow): string | null {
  if (row.masterCostLookupState === 'loading') {
    return 'Wait for Pricing Master cost lookup to finish';
  }
  if (row.masterCostLookupState === 'missing') {
    return row.masterCostLookupError ?? 'Missing master cost — Pricing Master requires configuration';
  }
  if (row.masterCostLookupState === 'error') {
    return row.masterCostLookupError ?? 'Pricing Master cost lookup failed';
  }
  const cost = row.rateSnapshot?.cost;
  if (cost == null || !Number.isFinite(Number(cost))) {
    return 'Missing master cost — complete category, role, and experience';
  }
  return null;
}