import { expect, test } from "@playwright/test";

// The Risk Management Lab and the Market Simulator, end to end against a running
// backend: every figure here comes from labelled synthetic inputs.

test("the risk lab loads the synthetic fixture and runs a report", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/risk");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByText(/not actual performance/).first()).toBeVisible();

  await page.getByRole("button", { name: "Load synthetic fixture" }).click();
  const newReport = page.getByRole("button", { name: "New report" });
  await expect(newReport).toBeEnabled({ timeout: 30000 });
  await newReport.click();
  await page.getByRole("button", { name: "Run report" }).click();
  await expect(page.getByLabel("Headline figures of the report")).toBeVisible({
    timeout: 60000,
  });

  await page
    .getByRole("navigation", { name: "Risk Lab panels" })
    .getByRole("link", { name: "Monte Carlo" })
    .click();
  await expect(page).toHaveURL(/\/risk\/monte-carlo/);
  await expect(page.getByText("Loss probability").first()).toBeVisible();
  expect(errors).toEqual([]);
});

test("the market simulator runs a simulation and replays its snapshots", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/simulator/markets");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page).toHaveURL(/\/simulator\/markets\/[^/]+$/, {
    timeout: 60000,
  });
  const position = page.getByLabel("Replay position");
  await expect(position).toBeVisible({ timeout: 30000 });
  await page.getByRole("button", { name: "First snapshot" }).click();
  await expect(position).toHaveAttribute("aria-valuetext", /snapshot 1 of/);
  await page.getByRole("button", { name: "Forward one snapshot" }).click();
  await expect(position).toHaveAttribute("aria-valuetext", /snapshot 2 of/);
  await expect(page.getByLabel("Order book").first()).toBeVisible();
  expect(errors).toEqual([]);
});
