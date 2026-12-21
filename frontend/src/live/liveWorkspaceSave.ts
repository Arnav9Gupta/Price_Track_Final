import type { WorkCopy } from '../domain/types';
import type { OdcRow } from '../domain/types';
import type { ApiAdditionalCost } from './apiTypes';
import { attachPt5bCostTypeIds } from './liveAdditionalCostCatalog';
import { validateAndBuildAdditionalCosts } from './liveAdditionalCostPayload';
import { persistResolvableResourceRates, syncResourceWork, workHasResolvableUnpersistedRates } from './liveResourceSync';
import type { AppDatabase } from '../domain/types';
import { fetchDraftRevision, postDraftReopen, putAdditionalCosts } from '../services/liveApiAdapter';

export type LiveWorkspaceSaveOptions = {
  includeAdditionalCosts: boolean;
};

export type LiveWorkspaceSaveResult = {
  currentRevision: string | null;
  resourcesSaved: boolean;
  additionalCostsSaved: boolean;
  draftRevised: boolean;
};

export class LiveWorkspaceSaveError extends Error {
  resourcesSaved: boolean;
  additionalCostsSaved: boolean;

  constructor(
    message: string,
    partial: { resourcesSaved: boolean; additionalCostsSaved: boolean },
    options?: { cause?: unknown },
  ) {
    super(message, options);
    this.name = 'LiveWorkspaceSaveError';
    this.resourcesSaved = partial.resourcesSaved;
    this.additionalCostsSaved = partial.additionalCostsSaved;
  }
}

export type LiveWorkspaceReopenHints = {
  permitted?: boolean | null;
  blockReason?: string | null;
};

export async function ensureEditableWorkingDraft(caseId: string): Promise<{
  currentRevision: string | null;
  revised: boolean;
  draftStatus: string;
  resourcesWritable: boolean;
  effectiveRatesWritable: boolean;
}> {
  const revisionRow = (await fetchDraftRevision(caseId)) as {
    current_revision?: string;
    draft_status?: string;
    resources_writable?: boolean;
    effective_rates_writable?: boolean;
    reopen_permitted?: boolean;
    reopen_block_reason?: string;
  };
  const status = revisionRow?.draft_status ?? 'Unknown';
  if (status === 'Editable') {
    return {
      currentRevision: revisionRow?.current_revision ?? null,
      revised: false,
      draftStatus: status,
      resourcesWritable: revisionRow?.resources_writable === true,
      effectiveRatesWritable: revisionRow?.effective_rates_writable === true,
    };
  }
  if (status === 'Locked') {
    if (!revisionRow?.reopen_permitted) {
      throw new Error(
        revisionRow?.reopen_block_reason ||
          'Working Draft is locked — revision is not permitted for this case',
      );
    }
    const reopened = (await postDraftReopen(caseId)) as {
      current_revision?: string;
      draft_status?: string;
      resources_writable?: boolean;
      effective_rates_writable?: boolean;
      revised?: boolean;
    };
    return {
      currentRevision: reopened?.current_revision ?? null,
      revised: reopened?.revised === true,
      draftStatus: reopened?.draft_status ?? 'Editable',
      resourcesWritable: reopened?.resources_writable === true,
      effectiveRatesWritable: reopened?.effective_rates_writable === true,
    };
  }
  throw new Error(`Working Draft is ${status} — save is not permitted`);
}

export type LiveWorkspaceDraftSaveOptions = {
  saveResources: boolean;
  saveAdditionalCosts: boolean;
};

/** Persist selected workspace domains; never syncs resources when saveResources is false. */
export async function saveLiveWorkspaceDraft(
  caseId: string,
  work: WorkCopy,
  stagedOdc: OdcRow[],
  options: LiveWorkspaceDraftSaveOptions,
  additionalCostCatalog: ApiAdditionalCost[] = [],
  db?: AppDatabase,
): Promise<LiveWorkspaceSaveResult> {
  if (!options.saveResources && !options.saveAdditionalCosts) {
    throw new Error('No workspace domains selected for save');
  }

  let resourcesSaved = false;
  if (options.saveResources) {
    try {
      await syncResourceWork(caseId, work, db);
      resourcesSaved = true;
    } catch (error) {
      throw new LiveWorkspaceSaveError(
        error instanceof Error ? error.message : 'Resource save failed',
        { resourcesSaved: false, additionalCostsSaved: false },
        { cause: error },
      );
    }
  } else if (db && workHasResolvableUnpersistedRates(work, db)) {
    try {
      await persistResolvableResourceRates(caseId, work, db);
      resourcesSaved = true;
    } catch (error) {
      throw new LiveWorkspaceSaveError(
        error instanceof Error ? error.message : 'Effective rate persistence failed',
        { resourcesSaved: false, additionalCostsSaved: false },
        { cause: error },
      );
    }
  }

  if (!options.saveAdditionalCosts) {
    const revisionRow = (await fetchDraftRevision(caseId)) as { current_revision?: string };
    return {
      currentRevision: revisionRow?.current_revision ?? null,
      resourcesSaved,
      additionalCostsSaved: false,
      draftRevised: false,
    };
  }

  const stagedWithIds = attachPt5bCostTypeIds(stagedOdc, additionalCostCatalog);
  const { costs, error } = validateAndBuildAdditionalCosts(stagedWithIds);
  if (error) {
    throw new LiveWorkspaceSaveError(error, { resourcesSaved, additionalCostsSaved: false });
  }

  const revisionRow = (await fetchDraftRevision(caseId)) as { current_revision?: string };
  const revision = revisionRow?.current_revision;
  if (!revision) {
    throw new LiveWorkspaceSaveError(
      'Working draft revision unavailable — reload the case and try again',
      { resourcesSaved, additionalCostsSaved: false },
    );
  }

  try {
    const result = await putAdditionalCosts(caseId, { expected_revision: revision, costs });
    return {
      currentRevision: result.current_revision ?? revision,
      resourcesSaved,
      additionalCostsSaved: true,
      draftRevised: false,
    };
  } catch (error) {
    throw new LiveWorkspaceSaveError(
      error instanceof Error ? error.message : 'Additional Costs save failed',
      { resourcesSaved, additionalCostsSaved: false },
      { cause: error },
    );
  }
}

/** Persist resources and optionally Additional Costs (revision must be re-fetched between writes). */
export async function saveLiveWorkspace(
  caseId: string,
  work: WorkCopy,
  stagedOdc: OdcRow[],
  options: LiveWorkspaceSaveOptions,
  additionalCostCatalog: ApiAdditionalCost[] = [],
): Promise<LiveWorkspaceSaveResult> {
  return saveLiveWorkspaceDraft(caseId, work, stagedOdc, {
    saveResources: true,
    saveAdditionalCosts: options.includeAdditionalCosts,
  }, additionalCostCatalog);
}

export function liveWorkspaceSaveBlockedReason(
  draftStatus: string | null | undefined,
  reopen?: LiveWorkspaceReopenHints,
): string | null {
  if (!draftStatus || draftStatus === 'Editable') return null;
  if (draftStatus === 'Locked') {
    if (reopen?.permitted) return null;
    return (
      reopen?.blockReason ||
      'Working Draft is locked — save will reopen it only when revision is authorized'
    );
  }
  return `Working Draft is ${draftStatus} — save is not permitted until an editable Working Draft is available`;
}