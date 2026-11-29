import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { AppDataProvider, type AppDataContextValue, useAppData, useOpenCase as useOpenCaseShared } from '../context/AppDataContext';
import { evaluateRenewalAlerts } from '../domain/renewalAlerts';
import { pushPreviewNotification } from './previewActions';
import type { AppDatabase, NavEntry, UiState } from '../domain/types';
import { USERS } from '../domain/constants';
import { defaultUiState } from '../state/defaultUi';
import { loadPreviewDatabase, resetPreviewDatabase, savePreviewDatabase } from './previewStorage';
import { latest } from '../domain/permissions';
import { findCase, openCaseWork, viewVersion } from './previewActions';

type ToastFn = (msg: string, action?: { label: string; onClick: () => void }) => void;

export function PreviewProvider({ children, toast }: { children: ReactNode; toast: ToastFn }) {
  const [db, setDbState] = useState<AppDatabase>(() => loadPreviewDatabase());
  const [ui, setUiState] = useState<UiState>(defaultUiState);
  const dialogResolver = useRef<((v: string) => void) | null>(null);

  const persist = useCallback(() => {
    savePreviewDatabase(db);
  }, [db]);

  const setDb = useCallback((fn: (db: AppDatabase) => AppDatabase) => {
    setDbState((prev) => {
      const next = fn(prev);
      savePreviewDatabase(next);
      return next;
    });
  }, []);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setDb((d) => {
        const changed = evaluateRenewalAlerts(d, pushPreviewNotification);
        return changed ? { ...d, notifs: [...d.notifs], cases: [...d.cases] } : d;
      });
    }, 60000);
    return () => window.clearInterval(timer);
  }, [setDb]);

  const setUi = useCallback((patch: Partial<UiState> | ((prev: UiState) => Partial<UiState>)) => {
    setUiState((prev) => ({ ...prev, ...(typeof patch === 'function' ? patch(prev) : patch) }));
  }, []);

  const user = USERS.find((u) => u.id === ui.uid) ?? USERS[0];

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
    const next = resetPreviewDatabase();
    setDbState(next);
    setUiState({ ...defaultUiState(), menu: null, open: null });
    toast('Demo data reset (Preview Only)');
  }, [toast]);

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
      return {
        ...prev,
        open: entry.open,
        work: openCaseWork(c, v),
        dirty: false,
        overlayExpanded: entry.overlayExpanded,
        caseScrollAnchor: entry.anchor,
        scenarioOpen: null,
        additionalDraft: null,
      };
    },
    [db],
  );

  const openCase = useCallback(
    (id: string, anchor?: string) => {
      setDb((d) => {
        evaluateRenewalAlerts(d, pushPreviewNotification);
        return { ...d, notifs: [...d.notifs] };
      });
      const c = findCase(db, id);
      if (!c) return;
      const v = latest(c);
      const work = openCaseWork(c, v);
      setUi((prev) => ({
        navStack: prev.open ? prev.navStack : [...prev.navStack, snapshotNav(prev)],
        open: { id, v: v.n, an: anchor },
        work,
        dirty: false,
        menu: null,
        additionalDraft: null,
        additionalExpanded: false,
        scenarioOpen: null,
        overlayExpanded: false,
      }));
    },
    [db, setUi, setDb, snapshotNav],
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
    setUiState((prev) => {
      if (prev.open) {
        return { ...prev, open: null, work: null, dirty: false, scenarioOpen: null, additionalDraft: null, overlayExpanded: false };
      }
      if (!prev.navStack.length) {
        return { ...prev, open: null, work: null, dirty: false, scenarioOpen: null, additionalDraft: null };
      }
      const navStack = [...prev.navStack];
      const n = navStack.pop() as NavEntry;
      return restoreOpen(n, { ...prev, navStack });
    });
  }, [restoreOpen]);

  const value = useMemo<AppDataContextValue>(
    () => ({
      mode: 'preview',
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
    }),
    [db, ui, user, persist, setUi, setDb, toast, resetAll, openCase, closeCase, pushNav, deckBack, ask, resolveDialog],
  );

  return <AppDataProvider value={value}>{children}</AppDataProvider>;
}

export const usePreview = useAppData;
export const useOpenCase = useOpenCaseShared;