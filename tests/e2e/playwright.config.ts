import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  outputDir: "/tmp/results",
  fullyParallel: true,
  workers: 4,
  timeout: 30_000,
  expect: { timeout: 7_000 },
  forbidOnly: true,
  reporter: [["list"]],
  use: { baseURL: process.env.BASE_URL, ...devices["Desktop Chrome"], trace: "off" },
  projects: [
    { name: "login", testMatch: /login\.setup\.ts/ },
    { name: "journeys", testMatch: /.*\.spec\.ts/, dependencies: ["login"] },
  ],
});
