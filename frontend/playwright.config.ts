import { defineConfig } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const here = path.dirname(fileURLToPath(import.meta.url))

// E2E runs against the TEST stack (web 6123 -> api 9123, database var/test), started by scripts/test-all.sh.
const WEB = process.env.E2E_BASE_URL || 'http://127.0.0.1:6123'
const fakeMic = path.resolve(here, 'test-results/fixtures/mic-zh.wav')

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['json', { outputFile: 'test-results/e2e-results.json' }]],
  globalSetup: './e2e/global-setup.ts',
  use: {
    baseURL: WEB,
    channel: 'chrome',
    headless: true,
    viewport: { width: 426, height: 923 },
    locale: 'zh-CN',
    acceptDownloads: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    launchOptions: {
      args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${fakeMic}`,
        '--autoplay-policy=no-user-gesture-required'],
    },
  },
})
