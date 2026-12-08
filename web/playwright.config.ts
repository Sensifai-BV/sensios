import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";

const localChrome = "/usr/bin/google-chrome";
const executablePath =
  process.env.PLAYWRIGHT_EXECUTABLE_PATH ?? (existsSync(localChrome) ? localChrome : undefined);

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 45_000,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:24173",
    headless: true,
    launchOptions: {
      ...(executablePath ? { executablePath } : {}),
      args: ["--no-sandbox", "--disable-dev-shm-usage"]
    }
  },
  webServer: [
    {
      command:
        "../.venv/bin/python -m robotops.cli.main serve --host 127.0.0.1 --port 28780 --sandbox-seed",
      url: "http://127.0.0.1:28780/healthz",
      reuseExistingServer: false,
      timeout: 20_000
    },
    {
      command:
        "../.venv/bin/python ../tests/helpers/pw_acceptance_helper.py adapter-server --port 29331",
      url: "http://127.0.0.1:29331/_control/ping",
      reuseExistingServer: false,
      timeout: 20_000
    },
    {
      command: "npx vite preview --host 127.0.0.1 --port 24173 --strictPort",
      url: "http://127.0.0.1:24173",
      reuseExistingServer: false,
      timeout: 20_000
    }
  ]
});
