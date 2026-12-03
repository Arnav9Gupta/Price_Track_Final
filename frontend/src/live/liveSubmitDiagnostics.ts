/** Development-only submit-for-approval tracing (no secrets). */
declare const __LIVE_MODE__: boolean;

export function liveSubmitDiag(message: string, detail?: Record<string, unknown>): void {
  const isDev = typeof import.meta !== 'undefined' && Boolean(import.meta.env?.DEV);
  if (!isDev || !__LIVE_MODE__) return;
  if (detail && Object.keys(detail).length) {
    console.info(`[live-submit] ${message}`, detail);
  } else {
    console.info(`[live-submit] ${message}`);
  }
}