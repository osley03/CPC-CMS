import { defineConfig, devices } from '@playwright/test';

const uiPort = process.env.ICPCMS_TEST_UI_PORT || "5173";
const apiPort = process.env.ICPCMS_TEST_API_PORT || "8000";
const ui = "http://127.0.0.1:" + uiPort;
const health = "http://127.0.0.1:" + apiPort + "/health/";

export default defineConfig({
  testDir: './e2e',
  outputDir: 'test-results/' + uiPort,
  timeout: 420000,
  expect: { timeout: 25000 },
  workers: 1,
  use: {
    actionTimeout: 60000,
    navigationTimeout: 120000,
    baseURL: process.env.ICPCMS_E2E_BASE || ui,
    trace: 'retain-on-failure',
    launchOptions: {
      ...(process.env.ICPCMS_BROWSER_PATH ? { executablePath: process.env.ICPCMS_BROWSER_PATH } : {}),
      ...(process.platform === "win32" ? { args: ["--disable-gpu", "--disable-software-rasterizer"] } : {}),
    },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: process.env.ICPCMS_E2E_BASE ? undefined : [
    { command: 'node e2e/backend.mjs', url: health, timeout: 180000, env: { ICPCMS_API_PORT: apiPort, ICPCMS_UI_PORT: uiPort }, reuseExistingServer: false },
    { command: 'npm run dev -- --host 127.0.0.1 --strictPort --port ' + uiPort, url: ui, timeout: 120000, env: { ICPCMS_API_PORT: apiPort }, reuseExistingServer: false },
  ],
});
