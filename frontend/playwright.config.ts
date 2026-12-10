import { defineConfig } from "@playwright/test";

/**
 * Playwright smoke tests for the v3 web frontend (T061). The webServer
 * builds the app first and serves the built output with `vite preview`
 * on port 5173, so the tests exercise the production build, not the dev
 * server. `reuseExistingServer` is false on purpose: a dev server already
 * running on 5173 must not be silently reused instead of the built app.
 * No backend runs during these tests, so every spec intercepts all
 * /api/** calls with Playwright route handlers and never hits a live
 * backend. `vite preview` serves no /api proxy; the tests do not need one.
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
    command: "npm run build && npx vite preview --port 5173",
    url: "http://localhost:5173",
    reuseExistingServer: false,
    timeout: 180_000,
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
