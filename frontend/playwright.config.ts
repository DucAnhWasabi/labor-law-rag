import { defineConfig } from "@playwright/test";

// Uses the installed Chrome (or PW_CHANNEL=msedge): nothing is downloaded.
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  workers: 3,
  use: {
    baseURL: "http://localhost:5174",
    channel: process.env.PW_CHANNEL ?? "chrome",
    locale: "vi-VN",
    timezoneId: "Asia/Ho_Chi_Minh",
  },
  webServer: {
    command: "npm run dev -- --port 5174 --strictPort",
    url: "http://localhost:5174",
    reuseExistingServer: false,
  },
});
