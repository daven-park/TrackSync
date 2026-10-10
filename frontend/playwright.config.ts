import { defineConfig, devices } from "@playwright/test";

import { E2E_ENV, STORAGE_STATE_PATH } from "./e2e/e2e-env";

/**
 * Runs against a real, built Next.js server *and* a real FastAPI backend
 * (both started here) -- this is what actually exercises `async` Server
 * Components end to end, which Vitest/RTL can't (see CONTRIBUTING.md 5.6).
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  // One worker: the specs that submit uploads share the e2e user's job list, and job-list.spec.ts asserts its
  // file is on top. Parallel submitters reorder each other (specs/011 T18).
  workers: 1,
  reporter: "list",
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: "http://localhost:3000",
    // Every test starts signed in as the seeded e2e user; signed-out tests opt out with an empty state.
    storageState: STORAGE_STATE_PATH,
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run python -m setlister.api.seed && uv run uvicorn setlister.api.main:app --port 8000",
      cwd: "..",
      // The dedicated e2e DB and test secret (R1). Never reuse a dev server: it has the dev DB and secret.
      env: E2E_ENV,
      url: "http://localhost:8000/health",
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "pnpm build && pnpm start",
      url: "http://localhost:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
