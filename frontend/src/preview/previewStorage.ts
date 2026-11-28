import type { AppDatabase } from '../domain/types';
import { seedDatabase, PREVIEW_STORAGE_KEY } from './seed';
import { evaluateRenewalAlerts } from '../domain/renewalAlerts';
import { enrichDeckDatabase } from './seedEnrich';
import { pushPreviewNotification } from './previewActions';

function hydratePreviewDb(raw: AppDatabase): AppDatabase {
  const db = enrichDeckDatabase(raw);
  if (evaluateRenewalAlerts(db, pushPreviewNotification)) savePreviewDatabase(db);
  return db;
}

export function loadPreviewDatabase(): AppDatabase {
  try {
    const j = localStorage.getItem(PREVIEW_STORAGE_KEY);
    if (j) return hydratePreviewDb(JSON.parse(j) as AppDatabase);
  } catch {
    /* ignore */
  }
  return hydratePreviewDb(seedDatabase());
}

export function savePreviewDatabase(db: AppDatabase): void {
  try {
    localStorage.setItem(PREVIEW_STORAGE_KEY, JSON.stringify(db));
  } catch {
    /* ignore */
  }
}

export function resetPreviewDatabase(): AppDatabase {
  try {
    localStorage.removeItem(PREVIEW_STORAGE_KEY);
  } catch {
    /* ignore */
  }
  return seedDatabase();
}