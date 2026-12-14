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

test("the risk lab fits a GARCH Monte Carlo and shows FVA beside CVA", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/risk");
  await page.getByRole("button", { name: "Load synthetic fixture" }).click();
  const newReport = page.getByRole("button", { name: "New report" });
  await expect(newReport).toBeEnabled({ timeout: 30000 });
  await newReport.click();

  await page.getByLabel("Monte Carlo model").selectOption("garch");
  await expect(
    page.getByText(/Fitted to the history \(at least 250/),
  ).toBeVisible();
  // The fixture's counterparties get a funding spread for the simplified FVA.
  const funding = page.getByLabel(/Funding spread for the simplified FVA/);
  await expect(funding).toHaveValue("50");
  const box = await funding.boundingBox();
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  await page.getByRole("button", { name: "Run report" }).click();
  await expect(page.getByLabel("Headline figures of the report")).toBeVisible({
    timeout: 60000,
  });

  const panels = page.getByRole("navigation", { name: "Risk Lab panels" });
  await panels.getByRole("link", { name: "Monte Carlo" }).click();
  await expect(page).toHaveURL(/\/risk\/monte-carlo/);
  await expect(
    page.getByRole("heading", {
      level: 2,
      name: /^Fitted parameters · GARCH\(1,1\)/,
    }),
  ).toBeVisible();
  await expect(page.getByText(/^α \+ β (=|from)/).first()).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 2, name: "References" }),
  ).toBeVisible();

  await panels.getByRole("link", { name: "Counterparty" }).click();
  await expect(
    page.getByRole("heading", {
      level: 2,
      name: "Funding adjustment (FVA), simplified",
    }),
  ).toBeVisible();
  await expect(page.getByText("FVA (simplified)").first()).toBeVisible();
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

  // Order-flow imbalance, the imbalance table and mark-outs, labelled simulated.
  const flow = page.getByRole("region", {
    name: "Order-flow imbalance · Simulated",
  });
  await expect(
    flow.getByLabel("Order-flow imbalance regression"),
  ).toBeVisible();
  await expect(
    page.getByRole("table", {
      name: "Liquidity cost by size from displayed depth",
    }),
  ).toBeVisible();
  const buckets = page.getByRole("region", {
    name: "Imbalance and the next mid move · Simulated",
  });
  await buckets.getByRole("button", { name: "30 events" }).click();
  await expect(
    buckets.getByRole("table", { name: /next 30 events by imbalance/ }),
  ).toBeVisible();
  const marks = page.getByRole("region", {
    name: "Adverse selection and mark-outs · Simulated",
  });
  await marks
    .getByRole("group", { name: "Mark-out horizon" })
    .getByRole("button", { name: "5 events" })
    .click();
  await expect(
    marks
      .getByRole("table", { name: /at 5 events/ })
      .getByText("Symmetric maker")
      .first(),
  ).toBeVisible();

  // The stored simulation downloads as verified JSON, and the list filters.
  const download = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Download the simulation as JSON" })
    .click();
  expect((await download).suggestedFilename()).toMatch(
    /^quanta-market_simulation-[0-9a-f]{12}\.json$/,
  );
  await page.goto("/simulator/markets?q=no-such-simulation");
  await expect(page.getByText("No rows match the filter")).toBeVisible();
  await page.getByRole("searchbox", { name: "Filter" }).fill("");
  await expect(
    page.getByRole("table", { name: "Stored market simulations" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("course and lesson pages link to the lab exercises built on them", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  // A lesson lists every exercise that names it as a prerequisite.
  await page.goto("/learn/29.4");
  const lesson = page.getByRole("region", {
    name: "Lab exercises for this lesson",
  });
  await expect(lesson.getByRole("listitem")).toHaveCount(4);
  await expect(lesson).toContainText("labelled synthetic data");
  // A course lists its labs: those that name it, with the exercises on its lessons.
  await page.goto("/curriculum/microstructure-execution");
  const course = page.getByRole("region", { name: "Practical lab exercises" });
  await expect(
    course.getByRole("heading", { level: 3, name: "Market Simulator" }),
  ).toBeVisible();
  await course
    .getByRole("link", {
      name: "Compare price-time priority against pro-rata allocation",
    })
    .click();
  await expect(page).toHaveURL(/\/labs\/exercises\/sim-matching-rules$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "price-time priority",
  );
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

  // Indicator overlays on the candles: off by default, drawn with a legend.
  const candles = page.getByRole("region", { name: "Candles" });
  await expect(candles.getByText("SMA 5")).toHaveCount(0);
  await candles.getByLabel("Overlay period in bars").fill("5");
  await candles.getByLabel("SMA").check();
  await candles.getByLabel("Session VWAP").check();
  await expect(candles.getByText("SMA 5")).toBeVisible();
  await expect(candles.locator(".recharts-legend-wrapper")).toContainText(
    "Session VWAP",
  );
  expect(errors).toEqual([]);
});

test("the research workbench lists a study made here and keeps the sandbox as a tab", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  // page.request shares the page's guest cookie, so the hub sees this owner's study.
  await page.goto("/workbench");
  const title = `E2E workbench study ${Date.now()}`;
  const created = await page.request.post("/api/v1/research/experiments", {
    data: {
      title,
      hypothesis:
        "A 20/150 moving-average crossover beats buy-and-hold on Sharpe after costs.",
      run: false,
    },
  });
  expect(created.status()).toBe(201);
  const experiment = await created.json();
  const started = await page.request.post(
    `/api/v1/research/experiments/${experiment.id}/studies`,
    {
      data: {
        algorithm: "random",
        objective: "sharpe",
        seed: 1,
        max_trials: 4,
      },
    },
  );
  expect(started.status()).toBe(202);
  const study = await started.json();
  await expect
    .poll(
      async () =>
        (
          await (
            await page.request.get(`/api/v1/research/runs/${study.id}`)
          ).json()
        ).status,
      { timeout: 90000 },
    )
    .toBe("completed");

  // The sidebar's Research Workbench is the hub.
  // The nav item, not the language switcher's link to the same page.
  await page.locator(`.sidebar a.nav-item[href="/workbench"]`).click();
  await expect(page).toHaveURL(/\/workbench$/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Research Workbench" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 2, name: "Research Overview" }),
  ).toBeVisible();
  await expect(
    page.getByRole("list", { name: "Counts across your experiments" }),
  ).toContainText("Studies");

  // The Studies tab lists the study with its algorithm, status and data label.
  const tabs = page.getByRole("navigation", {
    name: "Research Workbench tabs",
  });
  await tabs.getByRole("link", { name: "Studies", exact: true }).click();
  await expect(page).toHaveURL(/\/workbench\/studies$/);
  await expect(page).toHaveTitle(/^Studies · Quanta$/);
  const row = page.getByRole("row").filter({ hasText: title });
  await expect(row).toContainText("Random search");
  await expect(row).toContainText("Completed");
  await expect(row).toContainText("Simulated data");
  await expect(
    page.getByRole("columnheader", { name: /Best value \(in-sample\)/ }),
  ).toBeVisible();
  // "Study #n" opens that study in its experiment's Optimization section.
  await row
    .getByRole("link", { name: new RegExp(`^Open study #\\d+ of ${title}$`) })
    .click();
  await expect(page).toHaveURL(
    new RegExp(`/research/${experiment.id}\\?study=${study.id}#optimization$`),
  );
  await expect(page.locator("#optimization")).toBeVisible();

  // With a row to show, the comparison check box is a 24px target, and the
  // tables become cards that fit a phone without sideways scrolling.
  await page.goto("/workbench/comparisons");
  const check = page.getByRole("checkbox", {
    name: `Compare Study #${study.number} of #${experiment.number} ${title}`,
  });
  await expect(check).toBeVisible();
  const box = await check.boundingBox();
  expect(box?.width ?? 0).toBeGreaterThanOrEqual(24);
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  for (const width of [375, 320]) {
    await page.setViewportSize({ width, height: 812 });
    for (const tab of ["studies", "comparisons"]) {
      await page.goto(`/workbench/${tab}`);
      await expect(page.getByText(title).first()).toBeVisible();
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow, `/workbench/${tab} at ${width}px`).toBeLessThanOrEqual(
        1,
      );
    }
  }
  await page.setViewportSize({ width: 1440, height: 1000 });

  // The sandbox is a tab, and an old /lab link lands on it with its tool.
  await page.goto("/workbench");
  await page
    .getByRole("navigation", { name: "Research Workbench tabs" })
    .getByRole("link", { name: "Sandbox", exact: true })
    .click();
  await expect(page).toHaveURL(/\/workbench\/sandbox$/);
  await expect(
    page.getByRole("heading", { level: 2, name: /Ideas become clearer/ }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Market sandbox", exact: true }),
  ).toBeVisible();
  await page.goto("/lab?tool=valuation");
  await expect(page).toHaveURL(/\/workbench\/sandbox\?tool=valuation$/);
  await expect(page.locator(".valuation-hero-number strong")).toBeVisible();
  expect(errors).toEqual([]);
});

test("an earlier dataset version is restored after an in-app confirmation", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  // The restore asks in the page; a browser dialog would fail the test.
  page.on("dialog", (dialog) => {
    errors.push(`unexpected ${dialog.type()} dialog`);
    void dialog.dismiss();
  });
  await page.goto("/data-lab");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  // Two user-supplied versions of one store, uploaded through the API.
  const rows = (close: number) =>
    "date,symbol,open,high,low,close,volume\n" +
    ["2024-01-02", "2024-01-03", "2024-01-04"]
      .map((d) => `${d},USR.A,${close},${close + 1},${close - 1},${close},1000`)
      .join("\n");
  const upload = async (close: number, params: string) => {
    const response = await page.request.post(
      `/api/v1/data/ingest?format=csv&${params}`,
      {
        data: rows(close),
        headers: { "Content-Type": "application/octet-stream" },
      },
    );
    expect(response.status()).toBe(201);
    return (await response.json()) as { dataset_id: string; state: string };
  };
  const first = await upload(10, `name=e2e-restore-${Date.now()}`);
  expect(first.state).toBe("completed");
  await upload(11, `dataset_id=${first.dataset_id}`);

  await page.goto("/data-lab/versions");
  const versions = page.getByRole("region", { name: "Versions" });
  await expect(
    versions.getByRole("heading", { name: "Versions (2)" }),
  ).toBeVisible();
  // The latest version has nothing to restore.
  await expect(
    versions.getByRole("button", { name: "Restore version 2" }),
  ).toBeDisabled();

  await versions.getByRole("button", { name: "Restore version 1" }).click();
  const dialog = page.getByRole("dialog", { name: "Restore version 1?" });
  await expect(dialog).toBeVisible();
  await expect(
    dialog.getByText(/v3 will be registered with the content of v1/),
  ).toBeVisible();
  await dialog.getByLabel(/Reason/).fill("v2 came from a bad export");
  await dialog.getByRole("button", { name: "Restore v1" }).click();
  await expect(dialog).toBeHidden();

  await expect(
    page.getByText("v3 registered with the content of v1."),
  ).toBeVisible();
  await expect(
    versions.getByRole("heading", { name: "Versions (3)" }),
  ).toBeVisible();
  await expect(
    versions.getByText("Restored from v1", { exact: true }),
  ).toBeVisible();
  const audit = versions.getByRole("list", { name: "Restore audit trail" });
  await expect(audit).toContainText("v3 restored from v1");
  await expect(audit).toContainText("v2 came from a bad export");
  expect(errors).toEqual([]);
});

test("uploaded trades, rates and FX become layers the Explorer reads", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/data-lab");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  const post = async (params: string, body: string) => {
    const response = await page.request.post(
      `/api/v1/data/ingest?format=csv&${params}`,
      { data: body, headers: { "Content-Type": "application/octet-stream" } },
    );
    expect(response.status()).toBe(201);
    const job = (await response.json()) as {
      dataset_id: string;
      state: string;
    };
    expect(job.state).toBe("completed");
    return job;
  };
  const bars =
    "date,symbol,open,high,low,close,volume\n" +
    ["2024-01-02", "2024-01-03"]
      .map((d) => `${d},LYR.A,10,11,9,10,1000`)
      .join("\n");
  const store = await post(`name=e2e-layers-${Date.now()}`, bars);
  await post(
    `kind=trades&dataset_id=${store.dataset_id}`,
    "time,symbol,price,size,side,trade_id\n" +
      "2024-01-02T14:30:00.123456Z,LYR.A,10.5,100,buy,t1\n" +
      "2024-01-02T14:31:00Z,LYR.A,10.6,50,sell,t2\n",
  );
  await post(
    `kind=rates&rate_unit=bps&dataset_id=${store.dataset_id}`,
    "curve_id,tenor,as_of,value,published_at\n" +
      "USD-OIS,3M,2024-01-02,525,2024-01-02T22:00:00Z\n",
  );
  await post(
    `kind=fx&dataset_id=${store.dataset_id}`,
    "pair,time,rate,fixing\n" + "eurusd,2024-01-02T16:00:00Z,1.0945,WMR16\n",
  );

  await page.goto(`/data-lab/explorer?dataset=${store.dataset_id}`);
  const panel = page.getByRole("region", { name: /Events and series/ });
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("Trades (ticks): 2 rows");
  const trades = panel.getByRole("table", {
    name: /Trades \(ticks\) of version 4/,
  });
  await expect(trades).toContainText("2024-01-02T14:30:00.123456+00:00");
  await expect(trades).toContainText("t2");

  await panel.getByLabel("Layer").selectOption("rates");
  const rates = panel.getByRole("table", {
    name: /Interest rates of version 4/,
  });
  await expect(rates).toContainText("0.0525");
  await panel.getByLabel("As of").fill("2024-01-02T21:00Z");
  await expect(panel.getByText("No row matches")).toBeVisible();

  await panel.getByLabel("Layer").selectOption("fx");
  await panel.getByLabel("Pair").fill("EUR/USD");
  const fx = panel.getByRole("table", { name: /FX rates of version 4/ });
  await expect(fx).toContainText("WMR16");
  await expect(fx).toContainText("1.0945");

  // The upload form offers the new kinds, and a rates file asks for its unit.
  await page.goto("/data-lab/ingestion");
  await page.getByLabel("The file holds").selectOption("rates");
  await expect(page.getByLabel("Rate values are in")).toHaveValue("percent");
  expect(errors).toEqual([]);
});

test("the workbench compares runs of two experiments with their prediction metrics in and out of sample", async ({
  page,
}) => {
  test.setTimeout(180000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/workbench");
  // Two experiments on two dataset versions (two seeds), with the slow stress
  // tests switched off; run one after the other.
  const stamp = Date.now();
  const made: { id: string; number: number; title: string; seed: number }[] =
    [];
  for (const seed of [42, 7]) {
    const title = `E2E compare seed ${seed} ${stamp}`;
    const created = await page.request.post("/api/v1/research/experiments", {
      data: {
        title,
        hypothesis:
          "A 20/150 moving-average crossover beats buy-and-hold on Sharpe after costs.",
        spec: {
          dataset: { params: { years: 3, seed } },
          strategy: {
            parameters: [
              { name: "fast", values: [20] },
              { name: "slow", values: [150] },
            ],
            base: { fast: 20, slow: 150 },
          },
          validation: { permutations: 0, seed_paths: 0 },
        },
        run: true,
      },
    });
    expect(created.status()).toBe(201);
    const experiment = await created.json();
    await expect
      .poll(
        async () =>
          (
            await (
              await page.request.get(
                `/api/v1/research/runs/${experiment.active_run.id}`,
              )
            ).json()
          ).status,
        { timeout: 90000 },
      )
      .toBe("completed");
    made.push({ id: experiment.id, number: experiment.number, title, seed });
  }

  // Pick one run of each in the Comparisons tab, with its dataset version.
  await page.goto("/workbench/comparisons");
  for (const experiment of made) {
    const row = page.getByRole("row").filter({ hasText: experiment.title });
    await expect(row).toContainText(
      new RegExp(`seed ${experiment.seed} · 3y v\\d+`),
    );
    await page
      .getByRole("checkbox", {
        name: `Compare Run #1 of #${experiment.number} ${experiment.title}`,
      })
      .check();
  }
  await page.getByRole("link", { name: "Compare 2 runs" }).click();
  await expect(page).toHaveURL(/\/research\/compare\?runs=/);
  await expect(
    page.getByRole("heading", { level: 1, name: "2 runs side by side" }),
  ).toBeVisible({ timeout: 30000 });
  // The header says the two runs read different dataset versions.
  await expect(
    page.getByText("These runs used different versions"),
  ).toBeVisible();
  await expect(page.getByText(/Dataset versions differ:/)).toBeVisible();

  // The ML metrics, each scope labelled in or out of sample.
  const ml = page.getByRole("table", { name: "Directional prediction (ML)" });
  await expect(ml).toBeVisible();
  await expect(
    ml.getByRole("columnheader", {
      name: /In sample \(selected configuration\)/,
    }),
  ).toHaveCount(2);
  await expect(
    ml.getByRole("columnheader", {
      name: /Out of sample \(selected configuration\)/,
    }),
  ).toHaveCount(2);
  await expect(
    ml.getByRole("row", { name: /Accuracy \(signal against/ }),
  ).toContainText("%");
  // AUC needs a continuous score: the cell says why there is none.
  await expect(ml.getByRole("row", { name: /^AUC/ })).toContainText("n/a");
  await expect(
    page.getByRole("list", { name: "Notes on Directional prediction (ML)" }),
  ).toContainText("Not applicable");
  // The drawdown table counts bars, and execution says it was not simulated.
  await expect(
    page
      .getByRole("table", { name: "Drawdown" })
      .getByRole("row", { name: /Maximum drawdown duration/ }),
  ).toContainText(/\d+ bars?|not recovered/);
  await expect(
    page.getByRole("table", { name: /Execution/ }).first(),
  ).toContainText("not simulated");
  expect(errors).toEqual([]);
});

test("two uploaded sources are reconciled with a price tolerance", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/data-lab");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const csv = (third: number) =>
    "date,symbol,open,high,low,close,volume\n" +
    [
      ["2024-01-02", 100],
      ["2024-01-03", third],
      ["2024-01-04", 102],
    ]
      .map(
        ([d, c]) =>
          `${d},RCN.A,${c},${Number(c) + 1},${Number(c) - 1},${c},1000`,
      )
      .join("\n");
  const upload = async (name: string, third: number) => {
    const response = await page.request.post(
      `/api/v1/data/ingest?format=csv&name=${name}-${Date.now()}`,
      {
        data: csv(third),
        headers: { "Content-Type": "application/octet-stream" },
      },
    );
    expect(response.status()).toBe(201);
    return ((await response.json()) as { dataset_id: string }).dataset_id;
  };
  const mine = await upload("e2e-recon-mine", 101);
  const other = await upload("e2e-recon-other", 101.2);

  await page.goto(`/data-lab/quality?dataset=${mine}`);
  const form = page.getByRole("form", {
    name: "Reconcile with another source",
  });
  await form.getByLabel("Reconcile with").selectOption(other);
  await form.getByLabel("Price tolerance (bp)").fill("5");
  await form.getByRole("button", { name: "Reconcile" }).click();
  await expect(
    page
      .getByRole("table", { name: "Quality rules" })
      .getByRole("cell", { name: "Cross-source reconciliation", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("combobox", { name: "Result", exact: true }),
  ).toContainText("reconciliation · fail");

  // About 20 bp apart: within a 25 bp tolerance the sources agree.
  await form.getByLabel("Price tolerance (bp)").fill("25");
  await form.getByRole("button", { name: "Reconcile" }).click();
  await expect(
    page
      .getByRole("combobox", { name: "Result", exact: true })
      .locator("option:checked"),
  ).toContainText("reconciliation · pass");
  expect(errors).toEqual([]);
});

test("a store's quality rules are configured, saved as a version, run, and drift is compared", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/data-lab");
  const loaded = await page.request.post("/api/v1/data/datasets/fixtures", {
    data: {},
  });
  expect([200, 201]).toContain(loaded.status());

  await page.goto("/data-lab/quality");
  const config = page.getByRole("region", { name: "Rule configuration" });
  await expect(config.getByText(/Default rules \(version 0/)).toBeVisible();

  // Include an opt-in rule; an out-of-order pair is refused before it is sent.
  const outliers = config.getByRole("group", {
    name: "Outliers (robust z-score)",
  });
  await outliers
    .getByRole("checkbox", { name: "Outliers (robust z-score)" })
    .check();
  await outliers.getByLabel("z_warn").fill("20");
  await expect(outliers.getByText("May not exceed z_fail.")).toBeVisible();
  const save = config.getByRole("button", { name: "Save configuration" });
  await expect(save).toBeDisabled();
  await outliers.getByLabel("z_warn").fill("6");
  await save.click();
  await expect(config.getByRole("status")).toHaveText("Saved as version 1.");
  await expect(config.getByText(/^Version 1, saved/)).toBeVisible();

  // A run without a body uses the saved version and records it.
  await page.getByRole("button", { name: "Run the rules now" }).click();
  await expect(page.getByText(/config v1 /)).toBeVisible();
  await expect(
    page
      .getByRole("table", { name: "Quality rules" })
      .getByRole("cell", { name: "Outliers (robust z-score)", exact: true }),
  ).toBeVisible();

  // Drift per security, then one security's histograms.
  const drift = page.getByRole("region", { name: "Distribution drift" });
  await drift.getByRole("button", { name: "Compare" }).click();
  const table = drift.getByRole("table", { name: "Drift by security" });
  await expect(table.getByRole("row").nth(1)).toBeVisible();
  await table
    .getByRole("button", { name: /^Histograms for / })
    .first()
    .click();
  await expect(drift.getByText(/: log returns$/)).toBeVisible();
  await expect(drift.getByText(/: volume buckets \(PSI /)).toBeVisible();

  // The editor and the drift tables fit a narrow screen without sideways scroll.
  for (const width of [320, 375]) {
    await page.setViewportSize({ width, height: 812 });
    await page.waitForTimeout(200);
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(overflow, `quality page at ${width}px`).toBeLessThanOrEqual(1);
  }
  expect(errors).toEqual([]);
});

test("a stream pipeline is designed, checked, run and monitored", async ({
  page,
}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/data-lab/pipelines");
  await page.evaluate(() =>
    localStorage.removeItem("quanta.dataLab.pipelineDraft"),
  );
  await page.reload();

  // The first template opens, and the server checks it as it stands.
  const editor = page.getByLabel("Specification (JSON)");
  await expect(editor).toHaveValue(/"type": "simulated"/);
  await expect(page.getByText(/^Valid\. Runs in this order:/)).toBeVisible();
  await expect(
    page
      .getByRole("list", { name: "Pipeline graph" })
      .getByText("preview_sink"),
  ).toBeVisible();

  // A broken specification lists its problems and cannot run.
  const good = await editor.inputValue();
  await editor.fill(good.replace('"preview_sink"', '"nowhere_sink"'));
  await expect(page.getByText(/^\d+ problems?$/)).toBeVisible();
  const run = page.getByRole("button", { name: "Run pipeline" });
  await expect(run).toBeDisabled();
  await editor.fill(good);
  await expect(page.getByText(/^Valid\./)).toBeVisible();

  // A bounded run opens in the monitor, labelled as synthetic.
  await page.getByLabel("Source events to read").fill("300");
  await run.click();
  await expect(page).toHaveURL(/\/data-lab\/streams\?run=/);
  await expect(page.getByRole("note")).toHaveText(/Simulated stream/);
  await expect(
    page.getByText("Stopped at its event bound: reproducible."),
  ).toBeVisible();
  await expect(page.getByRole("table", { name: "Stages" })).toBeVisible();
  await expect(
    page.getByRole("table", { name: /^Dead letters \(\d+; \d+ kept\)$/ }),
  ).toBeVisible();
  await expect(
    page.getByRole("table", { name: "Stream runs" }).getByRole("row"),
  ).toHaveCount(2);

  // The run downloads as its stored, verified JSON.
  const download = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Download the stream run as JSON" })
    .click();
  expect((await download).suggestedFilename()).toMatch(
    /^quanta-stream_run-[0-9a-f]{12}\.json$/,
  );

  // The runs list filters, and the filter is kept in the URL.
  const runsFilter = page.getByRole("searchbox", { name: "Filter" }).first();
  await runsFilter.fill("no-such-run");
  await expect(page.getByText("No rows match the filter")).toBeVisible();
  await expect(page).toHaveURL(/[?&]runs=no-such-run/);
  await page.reload();
  await expect(runsFilter).toHaveValue("no-such-run");
  await runsFilter.fill("");
  await expect(
    page.getByRole("table", { name: "Stream runs" }).getByRole("row"),
  ).toHaveCount(2);
  await expect(page).not.toHaveURL(/[?&]runs=/);

  // Both pages fit a narrow screen without sideways scroll.
  for (const path of ["streams", "pipelines"]) {
    if (path === "pipelines")
      await page.getByRole("button", { name: "Open in designer" }).click();
    for (const width of [320, 375]) {
      await page.setViewportSize({ width, height: 812 });
      await page.waitForTimeout(200);
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow, `${path} at ${width}px`).toBeLessThanOrEqual(1);
    }
    await page.setViewportSize({ width: 1280, height: 900 });
  }
  await expect(page).toHaveURL(/\/data-lab\/pipelines$/);
  await expect(editor).toHaveValue(/"type": "simulated"/);

  // The run can be deleted from the monitor.
  await page.goBack();
  await page.getByRole("button", { name: "Delete run" }).click();
  await expect(page.getByText("No stream runs yet")).toBeVisible();
  expect(errors).toEqual([]);
});

test("lab layouts resize, collapse, reorder and are kept across visits", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.setViewportSize({ width: 1280, height: 900 });

  // A split moves with the keyboard and by dragging, and the share is kept.
  await page.goto("/data-lab/pipelines");
  const handle = page.getByRole("separator", { name: "Editor width" });
  await expect(handle).toHaveAttribute("aria-valuenow", "67");
  await handle.focus();
  for (let i = 0; i < 5; i += 1) await page.keyboard.press("ArrowLeft");
  await expect(handle).toHaveAttribute("aria-valuenow", "57");
  const box = (await handle.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x - 150, box.y + 40, { steps: 5 });
  await page.mouse.up();
  const dragged = Number(await handle.getAttribute("aria-valuenow"));
  expect(dragged).toBeLessThan(57);
  await page.reload();
  await expect(handle).toHaveAttribute("aria-valuenow", String(dragged));
  await page.getByRole("button", { name: "Reset layout" }).click();
  await expect(handle).toHaveAttribute("aria-valuenow", "67");
  await expect(page.getByRole("button", { name: "Reset layout" })).toHaveCount(
    0,
  );

  // Narrow screens stack the panes and hide the handle.
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(handle).toBeHidden();
  await page.setViewportSize({ width: 1280, height: 900 });

  // A dashboard's panels collapse and move, and stay that way.
  await page.goto("/workbench");
  const counts = page.getByRole("button", { name: "Counts", exact: true });
  await expect(counts).toHaveAttribute("aria-expanded", "true");
  await counts.click();
  await expect(counts).toHaveAttribute("aria-expanded", "false");
  await expect(
    page.getByRole("list", { name: "Counts across your experiments" }),
  ).toBeHidden();
  await page.getByRole("button", { name: "Move Research pages up" }).click();
  await page.getByRole("button", { name: "Move Research pages up" }).click();
  const titles = page.locator(".lab-panel-toggle h3");
  await expect(titles).toHaveText([
    "Research pages",
    "Counts",
    "Recent activity",
  ]);
  await page.reload();
  await expect(titles).toHaveText([
    "Research pages",
    "Counts",
    "Recent activity",
  ]);
  await expect(
    page.getByRole("button", { name: "Counts", exact: true }),
  ).toHaveAttribute("aria-expanded", "false");
  await page.getByRole("button", { name: "Reset layout" }).click();
  await expect(titles).toHaveText([
    "Counts",
    "Recent activity",
    "Research pages",
  ]);
  expect(errors).toEqual([]);
});

test("lab pages are pinned as a session strip, and lab shortcuts switch tabs", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.setViewportSize({ width: 1280, height: 900 });

  // No strip until a page is pinned.
  await page.goto("/risk");
  const strip = page.getByRole("navigation", { name: "Pinned lab pages" });
  await expect(strip).toHaveCount(0);
  const pin = page.getByRole("button", { name: "Pin page" });
  await pin.click();
  await expect(pin).toHaveAttribute("aria-pressed", "true");
  await expect(strip.getByRole("link")).toHaveText(["Risk Management Lab"]);

  // Pins from two labs persist across reloads and link between them.
  await page.goto("/data-lab/explorer");
  await page.getByRole("button", { name: "Pin page" }).click();
  await page.reload();
  await expect(strip.getByRole("link")).toHaveCount(2);
  await expect(strip.getByRole("link", { name: /Explorer/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await strip.getByRole("link", { name: "Risk Management Lab" }).click();
  await expect(page).toHaveURL(/\/risk$/);
  await expect(page.getByRole("button", { name: "Pin page" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  // [ and ] move between the lab's tabs; not while typing.
  await page.goto("/data-lab");
  const tabs = page.getByRole("navigation", { name: "Data Lab pages" });
  await expect(tabs.locator('a[aria-current="page"]')).toHaveCount(1);
  await page.locator("body").press("]");
  await expect(page).toHaveURL(/\/data-lab\/explorer/);
  await expect(tabs.getByRole("link", { name: "Explorer" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await page.keyboard.press("[");
  await expect(page).toHaveURL(/\/data-lab(\?|$)/);
  await page.keyboard.press("[");
  await expect(page).toHaveURL(/\/data-lab\/streams/);

  await page.goto("/data-lab/pipelines");
  const spec = page.getByLabel("Specification (JSON)");
  await expect(spec).toBeVisible();
  await spec.click();
  await page.keyboard.press("]");
  await expect(page).toHaveURL(/\/data-lab\/pipelines/);

  // ? opens the help, which can turn single keys off.
  await page.locator("body").click({ position: { x: 5, y: 5 } });
  await page.keyboard.press("?");
  const help = page.getByRole("dialog", { name: "Lab keyboard shortcuts" });
  await expect(help).toBeVisible();
  await help.getByRole("checkbox", { name: /Single-key shortcuts/ }).uncheck();
  await page.keyboard.press("Escape");
  await expect(help).toBeHidden();
  await page.keyboard.press("]");
  await expect(page).toHaveURL(/\/data-lab\/pipelines/);
  await page.reload();
  await expect(spec).toBeVisible();
  await page.keyboard.press("?");
  await expect(help).toBeHidden();
  await page.getByRole("button", { name: "Shortcuts" }).click();
  await expect(help).toBeVisible();
  await help.getByRole("checkbox", { name: /Single-key shortcuts/ }).check();
  await page.keyboard.press("Escape");

  // Unpinning removes a page, and the strip goes with the last one.
  await page.goto("/workbench");
  await expect(strip).toBeVisible();
  for (const name of ["Unpin Risk Management Lab", /^Unpin .*Explorer/]) {
    await strip.getByRole("button", { name }).click();
  }
  await expect(strip).toHaveCount(0);
  expect(errors).toEqual([]);
});
