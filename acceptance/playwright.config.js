// P0 acceptance config: drives the REAL Rust release binary over real HTTP.
// - storageState comes from global-setup (legitimate login + forced first
//   Dashboard-password setup through the real UI).
// - No webServer mocking: CI starts the binary itself; locally point
//   P0_BASE at a running server with the same env contract.
const { defineConfig } = require('@playwright/test');
const path = require('path');

const BASE = process.env.P0_BASE || 'http://127.0.0.1:18999';

module.exports = defineConfig({
  testDir: './tests',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-report', open: 'never' }],
  ],
  globalSetup: require.resolve('./global-setup.js'),
  outputDir: 'test-results',
  use: {
    baseURL: BASE,
    storageState: path.join(__dirname, 'auth.json'),
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    locale: 'zh-TW',
    timezoneId: 'Asia/Taipei',
  },
  projects: [
    { name: 'chromium-desktop', use: { viewport: { width: 1440, height: 900 } } },
  ],
});
