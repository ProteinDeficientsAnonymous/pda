import path from 'node:path';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  test: {
    // Scope Vitest to src/ so it never picks up the Playwright e2e/ specs
    // (calling Playwright's test() under Vitest throws).
    include: ['src/**/*.{test,spec}.{ts,tsx}', 'visual/**/*.test.ts'],
    environment: 'jsdom',
    // jsdom defaults to localhost:3000, so unmocked API calls would reach a running dev server.
    environmentOptions: { jsdom: { url: 'http://localhost:1' } },
    globals: true,
    setupFiles: ['./src/test/isolateFile.ts', './src/test/setup.ts'],
    css: true,
    isolate: false,
    coverage: {
      provider: 'v8',
      // repo-root-relative SF paths so diff-cover matches them against git diff paths
      reporter: [['lcovonly', { projectRoot: path.resolve(__dirname, '..') }]],
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.{test,spec}.{ts,tsx}', 'src/test/**', 'src/**/*.gen.ts'],
    },
  },
});
