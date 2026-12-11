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

test("the lab exercises filter, open a guided exercise and keep a ticked criterion", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));

  // A lab's landing page links to its own exercises.
  await page.goto("/data-lab");
  await page.getByRole("link", { name: "Exercises for this lab" }).click();
  await expect(page).toHaveURL(/\/labs\/exercises\?lab=data-lab$/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Lab exercises" }),
  ).toBeVisible();
  const labs = page.getByRole("group", { name: "Filter by lab" });
  await expect(
    labs.getByRole("button", { name: /^Financial Data Lab/ }),
  ).toHaveAttribute("aria-pressed", "true");

  // Back to every lab, then filter by mode and search a title.
  await labs.getByRole("button", { name: /^All/ }).click();
  const status = page.getByRole("status").filter({ hasText: /exercises/ });
  await expect(status).toHaveText(/^\d+ exercises in 4 labs/);
  await labs.getByRole("button", { name: /^Financial Data Lab/ }).click();
  await page
    .getByRole("group", { name: "Filter by mode" })
    .getByRole("button", { name: /^Guided Lab/ })
    .click();
  await expect(page).toHaveURL(/lab=data-lab/);
  await expect(page).toHaveURL(/mode=guided/);
  await expect(status).toHaveText(/^\d+ of \d+ exercises/);
  await page.getByLabel("Search exercises by title").fill("duplicate");
  await expect(status).toHaveText(/^1 of \d+ exercises/);

  await page
    .getByRole("link", {
      name: "Detect duplicate and inconsistent market records",
    })
    .click();
  await expect(page).toHaveURL(/\/labs\/exercises\/data-duplicates$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Detect duplicate and inconsistent market records",
  );
  await expect(page.getByText("Guided Lab").first()).toBeVisible();
  // Prerequisites link to the lesson reader, with the lesson's title.
  const lesson = page
    .getByRole("region", { name: "Prerequisite lessons" })
    .getByRole("link")
    .first();
  await expect(lesson).toHaveAttribute("href", /^\/learn\/\d+\.\d+$/);
  await expect(lesson).toHaveText(/^Lesson \d+\.\d+ · \S/);

  // Tick a criterion; it survives a reload, as other learner state does.
  const steps = page.getByRole("region", { name: "Steps" });
  await expect(steps.getByText("POST /api/v1/data/ingest?")).toBeVisible();
  const criterion = page.getByRole("checkbox", {
    name: /duplicates_dropped is 1/,
  });
  await criterion.check();
  const progress = page
    .getByRole("region", { name: "Evaluation criteria" })
    .getByRole("status");
  await expect(progress).toHaveText(/^1 of \d+ met$/);
  await page.reload();
  await expect(
    page.getByRole("checkbox", { name: /duplicates_dropped is 1/ }),
  ).toBeChecked();
  await expect(progress).toHaveText(/^1 of \d+ met$/);
  expect(errors).toEqual([]);
});

test("a scripted user order rests in the book and shows in the L3 queue", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/simulator/markets");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  // The template: a buy limit 2% below the reference a minute into continuous
  // trading, inside the default band, so it rests until the closing call.
  await page.getByRole("button", { name: "+ Add a scripted user" }).click();
  const entry = page.getByLabel("Instruction 1");
  await expect(entry.getByLabel("Submit reference")).toHaveValue("order-1");
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page).toHaveURL(/\/simulator\/markets\/[^/]+$/, {
    timeout: 60000,
  });

  // The workspace opens on the last snapshot of continuous trading.
  const blotter = page.getByRole("table", { name: "Your orders blotter" });
  await expect(blotter).toBeVisible({ timeout: 30000 });
  const row = blotter.getByRole("row").filter({ hasText: "order-1" });
  await expect(row).toContainText("open");
  await expect(row).toContainText("Limit");
  const l3 = page.getByLabel("L3 order book");
  await expect(l3.getByRole("row", { name: "Your order order-1" })).toBeVisible(
    {
      timeout: 30000,
    },
  );
  await expect(l3).toContainText("shown for your order");
  await expect(
    page.getByRole("table", { name: "Your order events" }),
  ).toContainText("Accepted: 100 at 98.00");
  expect(errors).toEqual([]);
});
