import { defineConfig, devices } from '@playwright/test';
import { TEST_NOW } from './e2e/clock';

const reuseManagedServers = process.env.PILATES_E2E_MANAGED === '1';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: process.env.CI
    ? [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]]
    : 'list',
  timeout: 30_000,
  expect: { timeout: 7_000 },
  use: {
    baseURL: 'http://127.0.0.1:5174',
    trace: 'retain-on-failure',
    locale: 'es-ES',
    timezoneId: 'Europe/Madrid',
    ...devices['Desktop Chrome'],
    launchOptions: { channel: 'chrome' },
  },
  webServer: [
    {
      command:
        'uv run uvicorn backend.app.main:app --host 127.0.0.1 --port 8001',
      url: 'http://127.0.0.1:8001/api/health',
      reuseExistingServer: reuseManagedServers,
      timeout: 120_000,
      env: {
        DATABASE_URL: 'sqlite:///./data/playwright.sqlite',
        PILATES_DATABASE_URL: 'sqlite:///./data/playwright.sqlite',
        PILATES_E2E_AUTH: '1',
        PILATES_TEST_NOW: TEST_NOW,
      },
    },
    {
      command:
        'node ../node_modules/vite/bin/vite.js preview --configLoader runner --host 127.0.0.1 --port 5174 --strictPort',
      cwd: 'frontend',
      url: 'http://127.0.0.1:5174',
      reuseExistingServer: reuseManagedServers,
      timeout: 120_000,
      env: { PILATES_API_ORIGIN: 'http://127.0.0.1:8001' },
    },
  ],
});
