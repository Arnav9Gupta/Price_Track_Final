export type SavedCalculationSnapshot = {
  savedRevision: string;
  savedAt: string;
  financial: Record<string, unknown>;
};

const storageKey = (caseId: string) => `pt-saved-calc:${caseId.toLowerCase()}`;

/** Optional browser cache only — not authoritative. */
export function readSavedCalculationSnapshot(caseId: string): SavedCalculationSnapshot | null {
  if (typeof sessionStorage === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(storageKey(caseId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as SavedCalculationSnapshot;
    if (!parsed?.savedRevision || !parsed?.savedAt || !parsed?.financial) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function writeSavedCalculationSnapshot(caseId: string, snapshot: SavedCalculationSnapshot): void {
  if (typeof sessionStorage === 'undefined') return;
  try {
    sessionStorage.setItem(storageKey(caseId), JSON.stringify(snapshot));
  } catch {
    /* quota / private mode */
  }
}

export type ApiSavedCalculation = {
  saved_revision?: string | null;
  saved_at?: string | null;
  financial_preview?: Record<string, unknown> | null;
  available?: boolean;
  source?: string;
};

function savedAtString(v: unknown): string | null {
  if (v == null) return null;
  return typeof v === 'string' ? v : String(v);
}

/**
 * SQL-backed Saved Calculation from GET draft/revision (or Save draft response).
 * sessionStorage is an optional cache when revision matches API.
 */
export function resolveSavedCalculationForBundle(
  caseId: string,
  draft: {
    saved_revision?: string | null;
    draft_saved_at?: string | null;
    current_revision?: string | null;
  } | null,
  apiSaved?: ApiSavedCalculation | null,
): { savedFinancial: Record<string, unknown> | null; draftSavedAt: string | null; savedRevision: string | null } {
  const savedRevision = draft?.saved_revision?.trim() || null;
  const draftSavedAt = savedAtString(draft?.draft_saved_at);
  if (!savedRevision || !draftSavedAt) {
    return { savedFinancial: null, draftSavedAt: null, savedRevision: null };
  }

  const apiRev = apiSaved?.saved_revision?.trim() || savedRevision;
  if (apiSaved && apiRev === savedRevision && apiSaved.available && apiSaved.financial_preview) {
    const at = savedAtString(apiSaved.saved_at) ?? draftSavedAt;
    writeSavedCalculationSnapshot(caseId, {
      savedRevision,
      savedAt: at,
      financial: apiSaved.financial_preview,
    });
    return {
      savedFinancial: apiSaved.financial_preview,
      draftSavedAt: at,
      savedRevision,
    };
  }

  const cached = readSavedCalculationSnapshot(caseId);
  if (cached && cached.savedRevision === savedRevision) {
    return {
      savedFinancial: cached.financial,
      draftSavedAt: cached.savedAt,
      savedRevision,
    };
  }

  return {
    savedFinancial: null,
    draftSavedAt,
    savedRevision,
  };
}