import { defineConfig } from "@playwright/test";

// Local stack: backend on 8001 (fresh SQLite store), frontend on 5174.
// Against a deployed stack: E2E_BASE_URL=https://<cloudfront> npx playwright test (no local servers).
const deployed = process.env.E2E_BASE_URL;
const db = "/tmp/solarsense-e2e.sqlite3";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 1,
  fullyParallel: false,
  reporter: [["list"]],
  use: { baseURL: deployed ?? "http://localhost:5174", trace: "retain-on-failure" },
  webServer: deployed
    ? undefined
    : [
        {
          command: `rm -f ${db} && cd ../backend && SQLITE_PATH=${db} uv run uvicorn app.main:app --port 8001`,
          url: "http://localhost:8001/health",
          reuseExistingServer: false,
          timeout: 120_000,
        },
        {
          command: "VITE_API_URL=http://localhost:8001 npx vite build --outDir dist-e2e && npx vite preview --outDir dist-e2e --port 5174 --strictPort --bypass-lock",
          url: "http://localhost:5174",
          reuseExistingServer: false,
          timeout: 60_000,
        },
      ],
});
