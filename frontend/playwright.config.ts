import { defineConfig } from "@playwright/test";

/**
 * Playwright smoke tests for the v3 web frontend (T061). The dev server
 * runs on port 5173 with an /api proxy to the backend; no backend runs
 * during these tests, so every spec intercepts all /api/** calls with
 * Playwright route handlers and never hits a live backend.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://localhost:5173",
    headless: true,
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
    timeout: 120_000,
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
