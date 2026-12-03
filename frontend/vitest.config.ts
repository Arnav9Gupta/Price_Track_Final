import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  define: {
    __PREVIEW_MODE__: false,
    __LIVE_MODE__: true,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.component.test.tsx', 'src/**/*.interaction.test.ts'],
    setupFiles: ['./src/test/setup.ts'],
  },
});