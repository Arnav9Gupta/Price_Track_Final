import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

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
        ? (() => {
            // Live UI calls relative URLs (same browser origin). Forward to FastAPI on loopback
            // without changeOrigin so Host stays localhost:5173 and matches the browser Origin header
            // for FastAPI _same_origin() — do not rewrite Origin or trust X-Forwarded-* for auth.
            const liveBackend = {
              target: 'http://127.0.0.1:8000',
              changeOrigin: false,
            } as const;
            return {
              '/auth': liveBackend,
              '/pricing-cases': liveBackend,
              '/opportunities': liveBackend,
              '/health': liveBackend,
              '/administration': liveBackend,
            };
          })()
        : undefined,
  },
}));