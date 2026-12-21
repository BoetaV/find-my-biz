import { defineConfig } from "@playwright/test";

// Needs the full stack running with demo data: make up migrate seed
export default defineConfig({
  testDir: "e2e",
  workers: 3,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3100", trace: "retain-on-failure" },
});
