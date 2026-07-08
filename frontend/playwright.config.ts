import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";
const apiURL = process.env.PLAYWRIGHT_API_URL ?? "http://localhost:8000";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: 1,
  timeout: 60_000,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "setup",
      testMatch: /auth\.setup\.ts/,
      timeout: 90_000,
    },
    {
      name: "public",
      testMatch: /public\.spec\.ts/,
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "dashboard",
      testMatch: /(smoke|routes|flows|portals)\.spec\.ts/,
      dependencies: ["setup"],
      use: {
        ...devices["Desktop Chrome"],
        storageState: "e2e/.auth/dashboard.json",
      },
    },
    {
      name: "mobile",
      testMatch: /mobile-pwa\.spec\.ts/,
      dependencies: ["setup"],
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
        storageState: "e2e/.auth/dashboard.json",
      },
    },
    {
      name: "portal",
      testMatch: /portal-client\.spec\.ts/,
      dependencies: ["setup"],
      use: {
        ...devices["Desktop Chrome"],
        storageState: "e2e/.auth/portal.json",
      },
    },
  ],
  webServer: [
    {
      command:
        "cd ../backend && python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000",
      url: `${apiURL}/health`,
      timeout: 120_000,
      reuseExistingServer: !process.env.CI,
      env: {
        ...process.env,
        ENV: "dev",
        MONGODB_URI: process.env.MONGODB_URI ?? "mongodb://127.0.0.1:27017/novaro",
        RATE_LIMIT_ENABLED: "false",
      },
    },
    {
      command: process.env.CI
        ? "npm run build && npm run start -- -p 3000"
        : "npm run dev -- -p 3000",
      url: baseURL,
      timeout: process.env.CI ? 180_000 : 120_000,
      reuseExistingServer: !process.env.CI,
      env: {
        ...process.env,
        NEXT_PUBLIC_API_URL: apiURL,
        BACKEND_URL: apiURL,
      },
    },
  ],
});

export { apiURL };
