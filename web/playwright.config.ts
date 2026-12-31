import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:4329";

export default defineConfig({
  testDir: "e2e",
  forbidOnly: Boolean(process.env["CI"]),
  use: { baseURL, trace: "retain-on-failure" },
  webServer: {
    command: "pnpm preview --ignore-lock --host 127.0.0.1 --port 4329",
    url: baseURL,
    reuseExistingServer: false,
  },
});
