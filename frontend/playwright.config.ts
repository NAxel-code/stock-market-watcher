import { defineConfig, devices } from '@playwright/test'

// CI #41 phase 6: end-to-end flows the six-ticker smoke test does not cover.
// E2E_BASE_URL: the deployment to test (a Vercel preview in CI, a local dev server locally).
// VERCEL_AUTOMATION_BYPASS_SECRET: lets the browser through Vercel Deployment Protection.
// E2E_CHANNEL: an installed browser to use instead of Playwright's own (e.g. msedge on a dev machine).
const bypass = process.env.VERCEL_AUTOMATION_BYPASS_SECRET

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.ts',
  timeout: 90_000,
  expect: { timeout: 30_000 },
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:3000',
    channel: process.env.E2E_CHANNEL,
    trace: 'retain-on-failure',
    extraHTTPHeaders: bypass
      ? { 'x-vercel-protection-bypass': bypass, 'x-vercel-set-bypass-cookie': 'true' }
      : undefined,
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
