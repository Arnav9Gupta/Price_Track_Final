import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import type { IncomingMessage, ServerResponse } from 'node:http';

function attachLiveProxyDiagnostics(
  proxy: { on: (event: string, handler: (...args: unknown[]) => void) => void },
  routePrefix: string,
) {
  proxy.on('proxyReq', (proxyReq: unknown, req: IncomingMessage) => {
    const correlation =
      (req.headers['x-request-id'] as string | undefined) ??
      (req.headers['X-Request-ID'] as string | undefined) ??
      'none';
    const method = req.method ?? 'GET';
    const url = req.url ?? '';
    // region agent log
    console.info(
      `[vite-live-proxy] → ${method} ${url} (route=${routePrefix}) correlation_id=${correlation}`,
    );
    // endregion
    if (correlation !== 'none' && proxyReq && typeof proxyReq === 'object') {
      const headers = (proxyReq as { setHeader?: (n: string, v: string) => void }).setHeader;
      if (headers) headers.call(proxyReq, 'X-Request-ID', correlation);
    }
  });
  proxy.on('proxyRes', (proxyRes: ServerResponse, req: IncomingMessage) => {
    const correlation =
      (req.headers['x-request-id'] as string | undefined) ??
      (req.headers['X-Request-ID'] as string | undefined) ??
      'none';
    const status = (proxyRes as { statusCode?: number }).statusCode ?? 0;
  // region agent log
    console.info(
      `[vite-live-proxy] ← ${status} ${req.method ?? 'GET'} ${req.url ?? ''} correlation_id=${correlation}`,
    );
    // endregion
  });
  proxy.on('error', (err: unknown, req: IncomingMessage) => {
    const correlation =
      (req.headers['x-request-id'] as string | undefined) ??
      (req.headers['X-Request-ID'] as string | undefined) ??
      'none';
    const message = err instanceof Error ? err.message : String(err);
    // region agent log
    console.error(
      `[vite-live-proxy] ✕ ${req.method ?? 'GET'} ${req.url ?? ''} correlation_id=${correlation} error=${message}`,
    );
    // endregion
  });
}

function liveBackendProxy() {
  const target = 'http://127.0.0.1:8000';
  return {
    target,
    changeOrigin: false,
    configure: (proxy: { on: (event: string, handler: (...args: unknown[]) => void) => void }) => {
      attachLiveProxyDiagnostics(proxy, 'live');
    },
  };
}

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  define: {
    __PREVIEW_MODE__: mode === 'preview',
    __LIVE_MODE__: mode === 'live',
  },
  server: {
    port: 5173,
    proxy:
      mode === 'live'
        ? {
            '/auth': liveBackendProxy(),
            '/pricing-cases': liveBackendProxy(),
            '/opportunities': liveBackendProxy(),
            '/health': liveBackendProxy(),
            '/administration': liveBackendProxy(),
          }
        : undefined,
  },
}));