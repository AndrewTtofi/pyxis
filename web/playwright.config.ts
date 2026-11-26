import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  // Tests share one backend (demo reset), so run them one at a time.
  workers: 1,
  fullyParallel: false,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    // Smoke-test a deployed stack: E2E_BASE_URL=https://<domain> E2E_API_URL=https://<domain>/api
    // E2E_USER=… E2E_PASSWORD=… (when DEMO_AUTH=on)
    httpCredentials: process.env.E2E_USER
      ? { username: process.env.E2E_USER, password: process.env.E2E_PASSWORD ?? "" }
      : undefined,
    ignoreHTTPSErrors: !!process.env.E2E_INSECURE,
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
