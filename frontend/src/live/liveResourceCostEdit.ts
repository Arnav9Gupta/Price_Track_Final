import type { AppDataMode } from '../context/AppDataContext';
import type { ResourceRow, WorkCopy } from '../domain/types';
import {
  applyLiveMasterCostLookupResult,
  beginLiveMasterCostLookup,
  fetchAuthoritativeMasterCost,
  liveResourceCostBlocksPersistence,
  prepareRowForLiveClassificationEdit,
  resourceClassificationKey,
} from './liveMasterCostResolve';

const CLASS_FIELDS = new Set(['cat', 'role', 'exp']);

export type LiveResourceCostEditContext = {
  mode: AppDataMode;
  caseId: string;
  personaEpoch: number;
  applyRow: (
    side: 'Onshore' | 'Offshore',
    rowId: string,
    update: (row: ResourceRow) => ResourceRow,
  ) => void;
};

function queueLiveMasterCostLookup(
  ctx: LiveResourceCostEditContext,
  side: 'Onshore' | 'Offshore',
  index: number,
  prepared: ResourceRow,
) {
  const key = resourceClassificationKey(side, prepared);
  if (!key) return;
  const target = {
    caseId: ctx.caseId,
    side,
    rowId: prepared.id,
    classificationKey: key,
    seq: prepared.masterCostLookupSeq ?? 0,
    personaEpoch: ctx.personaEpoch,
  };
  void fetchAuthoritativeMasterCost(ctx.caseId, side, prepared).then((result) => {
    ctx.applyRow(side, prepared.id, (current) => {
      const applied = applyLiveMasterCostLookupResult(current, target, {
        caseId: ctx.caseId,
        personaEpoch: ctx.personaEpoch,
        side,
        rowId: current.id,
        classificationKey: resourceClassificationKey(side, current),
        seq: target.seq,
      }, result);
      return applied ?? current;
    });
  });
}

export function afterLiveResourceFieldEdit(
  ctx: LiveResourceCostEditContext,
  side: 'Onshore' | 'Offshore',
  index: number,
  field: string,
  row: ResourceRow,
): ResourceRow {
  if (ctx.mode !== 'live' || !CLASS_FIELDS.has(field)) return row;
  const prepared = prepareRowForLiveClassificationEdit(side, row, field);
  queueLiveMasterCostLookup(ctx, side, index, prepared);
  return prepared;
}

export function scheduleInitialLiveMasterCostLookup(
  ctx: LiveResourceCostEditContext,
  side: 'Onshore' | 'Offshore',
  index: number,
  row: ResourceRow,
): ResourceRow {
  if (ctx.mode !== 'live') return row;
  if (!resourceClassificationKey(side, row)) return row;
  const prepared = beginLiveMasterCostLookup(row);
  queueLiveMasterCostLookup(ctx, side, index, prepared);
  return prepared;
}

/** After add/duplicate in Live Mode — resolve authoritative cost when classification is already complete. */
export function liveResourceRowAfterInsert(
  ctx: LiveResourceCostEditContext | null,
  side: 'Onshore' | 'Offshore',
  index: number,
  row: ResourceRow,
): ResourceRow {
  if (!ctx) return row;
  return scheduleInitialLiveMasterCostLookup(ctx, side, index, row);
}

export function workHasUnresolvedLiveMasterCosts(work: WorkCopy): boolean {
  return validateLiveWorkMasterCosts(work) != null;
}

export function validateLiveWorkMasterCosts(work: WorkCopy): string | null {
  for (const side of ['Onshore', 'Offshore'] as const) {
    const rows = side === 'Onshore' ? work.on : work.off;
    for (const row of rows) {
      const role = (row.role || row.roleLabel || '').trim();
      if (!row.cat.trim() || !role || !String(row.exp || '').trim()) continue;
      const block = liveResourceCostBlocksPersistence(row);
      if (block) return `${side}: ${block}`;
    }
  }
  return null;
}