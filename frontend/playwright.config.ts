import { defineConfig } from "@playwright/test";

// Uses the installed Chrome (or PW_CHANNEL=msedge): nothing is downloaded.
//   npm run e2e          screens (sample data, dev server) and flows (production build,
//                        real API code with scripted providers: scripts/e2e_server.py)
//   LIVE=1 npm run e2e   the running API on :8000 and the real model; uses quota
//                        (API_TARGET=http://127.0.0.1:8088/api: the production stack)
const live = Boolean(process.env.LIVE);
const python =
  process.env.PYTHON ??
  (process.platform === "win32"
    ? "..\\backend\\.venv\\Scripts\\python"
    : "../backend/.venv/bin/python");

const sample = "http://localhost:5174";
const built = "http://localhost:4174";
const preview = {
  command: "npm run build && npm run preview -- --port 4174 --strictPort",
  url: built,
  env: {
    API_TARGET: live
      ? (process.env.API_TARGET ?? "http://localhost:8000")
      : "http://127.0.0.1:8001",
  },
  reuseExistingServer: false,
};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: !live,
  workers: live ? 1 : 3,
  use: {
    channel: process.env.PW_CHANNEL ?? "chrome",
    locale: "vi-VN",
    timezoneId: "Asia/Ho_Chi_Minh",
  },
  projects: live
    ? [{ name: "live", testMatch: "live.spec.ts", use: { baseURL: built } }]
    : [
        { name: "units", testMatch: "units.spec.ts" },
        { name: "screens", testMatch: "screens.spec.ts", use: { baseURL: sample } },
        { name: "flows", testMatch: "flows.spec.ts", use: { baseURL: built } },
      ],
  webServer: live
    ? preview
    : [
        preview,
        {
          command: "npm run dev -- --port 5174 --strictPort",
          url: sample,
          reuseExistingServer: false,
        },
        {
          command: `${python} ../scripts/e2e_server.py`,
          url: "http://127.0.0.1:8001/health",
          reuseExistingServer: false,
        },
      ],
});
