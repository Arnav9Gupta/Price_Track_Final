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
        ? {
            '/auth': { target: 'http://127.0.0.1:8000', changeOrigin: true },
            '/pricing-cases': { target: 'http://127.0.0.1:8000', changeOrigin: true },
            '/opportunities': { target: 'http://127.0.0.1:8000', changeOrigin: true },
          }
        : undefined,
  },
}));