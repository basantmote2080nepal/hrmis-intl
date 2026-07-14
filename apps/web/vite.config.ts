/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/setupTests.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    // Playwright specs live in e2e/ — NEVER let vitest pick them up
    exclude: ['e2e/**', 'node_modules/**'],
    // Pin the API base so a developer's local .env (e.g. VITE_API_URL=:8030 to
    // dodge a port clash) can't shift the URL MSW handlers are registered on.
    env: { VITE_API_URL: 'http://localhost:8000' },
  },
});
