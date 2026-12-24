import { expect, test } from "@playwright/test";

// The simulated market terminal (docs/MARKET_TERMINAL.md): every figure on it is
// generated from a seed in the browser, so this needs no backend data.

test("the market terminal runs a labelled simulation, answers the desk chat and jumps to panels", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/simulator/terminal");
  await expect(page.getByRole("note")).toContainText("Simulated terminal");
  await expect(
    page.getByRole("heading", { name: "Quotes (simulated)" }),
  ).toBeVisible();
  await expect(
    page.getByRole("img", {
      name: "Shipping lanes, chokepoints and simulated tankers",
    }),
  ).toBeVisible();

  // The simulated clock advances on its own.
  const clock = page.getByLabel("Simulated clock");
  const before = await clock.textContent();
  await expect(clock).not.toHaveText(before ?? "", { timeout: 5000 });

  const chat = page.getByLabel(
    "Message the simulated desk, or type a command such as /help",
  );
  await chat.fill("/quote CRUDE");
  await chat.press("Enter");
  await expect(page.getByLabel("Desk chat messages")).toContainText(
    /CRUDE \d+\.\d{2}/,
  );

  await page.getByLabel("Function code").fill("CURVE");
  await page.getByLabel("Function code").press("Enter");
  await expect(page.locator("#tm-curve")).toHaveClass(/tm-focus/);

  // Pause stops the clock.
  await page.getByRole("button", { name: "Pause" }).click();
  const paused = await clock.textContent();
  await page.waitForTimeout(1500);
  await expect(clock).toHaveText(paused ?? "");
  expect(errors).toEqual([]);
});
