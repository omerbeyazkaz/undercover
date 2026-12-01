import { defineConfig } from "@playwright/test";

// The tests get their own backend, dashboard and database, so they never touch
// the dev servers or backend/undercover.db.
const env = {
  UNDERCOVER_DB: "e2e/undercover-e2e.db",
  UNDERCOVER_API: "http://127.0.0.1:8001",
};

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  workers: 1,
  use: { baseURL: "http://localhost:5174" },
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8001",
      url: "http://127.0.0.1:8001/api/health",
      env,
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5174 --strictPort",
      url: "http://localhost:5174",
      env,
      reuseExistingServer: false,
    },
  ],
});
