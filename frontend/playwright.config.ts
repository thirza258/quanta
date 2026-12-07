import { defineConfig, devices } from "@playwright/test";

/**
 * Three browser projects (PRD §16, "browser testing").
 *
 * `chromium` runs everything, including the screenshot comparisons. Those
 * compare against baselines rendered by one engine on one platform, so
 * running them anywhere else produces a wall of differences that say nothing
 * about the change under test — Firefox and WebKit shape text differently,
 * and that is not a regression.
 *
 * `firefox` and `webkit` therefore run the suites that assert behaviour and
 * computed layout rather than pixels: the responsive and accessibility rules,
 * the navigation shell, and the simulator's order entry and replay. Those are
 * the parts most likely to break on another engine, because they depend on
 * flexbox and grid sizing, `:has()`, `overflow` interactions and pointer
 * events rather than on anti-aliasing.
 */
const BEHAVIOUR = [
  "e2e/responsive.spec.ts",
  "e2e/accessibility.spec.ts",
  "e2e/sidebar.spec.ts",
  "e2e/simulator.spec.ts",
];

export default defineConfig({
  testDir: "./e2e",
  // Keep the snapshot filenames the suite already uses. Playwright adds the
  // project name once a config declares more than one, which would rename
  // every baseline and lose the history behind it — and only `chromium` ever
  // takes a screenshot, so there is nothing for a project name to separate.
  snapshotPathTemplate:
    "{testDir}/{testFileName}-snapshots/{arg}-{platform}{ext}",
  fullyParallel: false,
  workers: 1,
  timeout: 45000,
  use: {
    baseURL: process.env.TEST_URL || "http://127.0.0.1:5174",
    headless: true,
    viewport: { width: 1440, height: 1000 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 1000 },
        channel: process.env.CI ? undefined : "chrome",
      },
    },
    {
      name: "firefox",
      testMatch: BEHAVIOUR,
      use: {
        ...devices["Desktop Firefox"],
        viewport: { width: 1440, height: 1000 },
      },
    },
    {
      name: "webkit",
      testMatch: BEHAVIOUR,
      use: {
        ...devices["Desktop Safari"],
        viewport: { width: 1440, height: 1000 },
      },
    },
  ],
  reporter: "list",
});
