import { defineConfig, devices } from "@playwright/test";

/**
 * Runs against a real, built Next.js server *and* a real FastAPI backend
 * (both started here) -- this is what actually exercises `async` Server
 * Components end to end, which Vitest/RTL can't (see CONTRIBUTING.md 5.6).
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3000",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run python -m setlister.api.seed && uv run uvicorn setlister.api.main:app --port 8000",
      cwd: "..",
      url: "http://localhost:8000/health",
      reuseExistingServer: !process.env.CI,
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
