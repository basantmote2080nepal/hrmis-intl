import { defineConfig } from '@playwright/test';

/**
 * E2E against the REAL stack: Postgres+Redis must be up (`task dev`).
 * Playwright boots both the API (uvicorn :8020) and Vite (:5273) itself —
 * offset ports so a running dev environment doesn't collide.
 */
const API_PORT = 8020;
const WEB_PORT = 5273;

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: `uv run uvicorn app.main:app --port ${API_PORT}`,
      cwd: '../api',
      url: `http://localhost:${API_PORT}/healthz`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      // Browser origin is the e2e Vite port — must be CORS-allowed
      env: { CORS_ORIGINS: `http://localhost:${WEB_PORT}` },
    },
    {
      command: `pnpm exec vite --port ${WEB_PORT} --strictPort`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: { VITE_API_URL: `http://localhost:${API_PORT}` },
    },
  ],
});
