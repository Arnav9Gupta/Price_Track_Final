import type { AppDataContextValue } from '../context/AppDataContext';
import { defaultUiState } from '../state/defaultUi';
import type { AppDatabase, DemoUser, UiState, WorkCopy } from '../domain/types';

export function buildAppDataContextValue(
  db: AppDatabase,
  user: DemoUser,
  ui: UiState,
  mode: 'live' | 'preview' = 'live',
  extra?: Partial<AppDataContextValue>,
): AppDataContextValue {
  return {
    mode,
    db,
    ui,
    user,
    persist: () => undefined,
    setUi: () => undefined,
    setDb: () => undefined,
    toast: () => undefined,
    resetAll: () => undefined,
    openCase: () => undefined,
    closeCase: () => undefined,
    pushNav: () => undefined,
    deckBack: () => undefined,
    ask: async () => 'n',
    resolveDialog: () => undefined,
    liveCaseBundle: undefined,
    liveActions: undefined,
    liveSessionUserId: null,
    livePersonaEpoch: 0,
    liveCaseLoading: false,
    liveCaseHydrateError: null,
    ...extra,
  };
}

export function openUi(caseId: string, version: number, work: WorkCopy | null) {
  return { ...defaultUiState(), open: { id: caseId, v: version }, work };
}