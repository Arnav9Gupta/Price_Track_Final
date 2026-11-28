import { isLiveMode, isPreviewMode } from '../config/mode';

export type DataServiceMode = 'preview' | 'live' | 'production';

export function getDataServiceMode(): DataServiceMode {
  if (isPreviewMode) return 'preview';
  if (isLiveMode) return 'live';
  return 'production';
}

/** Live adapters must never be loaded in preview builds. */
export async function importLiveAdapter() {
  if (getDataServiceMode() === 'preview') {
    throw new Error('Live API adapter is not available in Preview Mode.');
  }
  return import('./liveApiAdapter');
}