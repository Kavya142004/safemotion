import { defineConfig } from '@playwright/test'

// Start the application first (see README), then run: npm run e2e
export default defineConfig({
  testDir: './e2e',
  timeout: 45_000,
  workers: 1,
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:8000',
    permissions: ['camera'],
    launchOptions: {
      args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
    },
  },
})
