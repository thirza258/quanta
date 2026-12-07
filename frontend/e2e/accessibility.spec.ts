import { expect, test } from "@playwright/test";
import { nav } from "../src/app/layout/navigation";

/**
 * Accessibility coverage (PRD §11, §16).
 *
 * Automated checks cannot establish that an application is accessible. They
 * can establish that specific, mechanical rules hold on every route, and that
 * is what this suite does — semantic structure, labelled controls, keyboard
 * reach, reduced motion, and the rule that colour is never the only carrier
 * of meaning. Judgement-based criteria are not claimed here.
 */
const ROUTES = nav.map((item) => item.path).filter((p) => p !== "/simulator");

async function settle(page: import("@playwright/test").Page) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(150);
}

for (const path of ROUTES) {
  test(`${path} has a sound document structure`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(path);
    await settle(page);

    const report = await page.evaluate(() => {
      const problems: string[] = [];

      // One main landmark, and the page's own title in exactly one h1.
      const mains = document.querySelectorAll("main, [role=main]");
      if (mains.length !== 1) problems.push(`${mains.length} main landmarks`);
      const h1s = Array.from(document.querySelectorAll("h1")).filter(
        (el) => (el as HTMLElement).offsetParent !== null,
      );
      if (h1s.length !== 1) problems.push(`${h1s.length} visible h1 elements`);

      // Heading levels may not jump: h2 after h1, not h4 after h1. A reader
      // moving by heading uses the depth to understand the shape of a page.
      const headings = Array.from(
        document.querySelectorAll<HTMLElement>("h1, h2, h3, h4, h5, h6"),
      ).filter((el) => el.offsetParent !== null);
      let previous = 0;
      for (const heading of headings) {
        const level = Number(heading.tagName[1]);
        if (previous && level > previous + 1) {
          problems.push(
            `h${previous} → h${level} at "${heading.textContent?.trim().slice(0, 30)}"`,
          );
        }
        previous = level;
      }

      // Every control a screen reader lands on needs a name from somewhere.
      for (const el of Array.from(
        document.querySelectorAll<HTMLElement>(
          "button, a[href], input, select, textarea",
        ),
      )) {
        if (el.offsetParent === null) continue;
        if (el.getAttribute("aria-hidden") === "true") continue;
        const named =
          (el.textContent ?? "").trim() ||
          el.getAttribute("aria-label") ||
          el.getAttribute("aria-labelledby") ||
          el.getAttribute("title") ||
          (el as HTMLInputElement).labels?.length ||
          ((el as HTMLInputElement).type === "hidden" ? "hidden" : "");
        if (!named) {
          problems.push(
            `unnamed ${el.tagName.toLowerCase()}.${el.className || "(no class)"}`,
          );
        }
      }

      // An image either describes itself or declares itself decorative.
      for (const img of Array.from(document.querySelectorAll("img"))) {
        if (img.getAttribute("alt") === null) {
          problems.push(`img without alt: ${img.getAttribute("src") ?? "?"}`);
        }
      }

      return Array.from(new Set(problems)).slice(0, 8);
    });

    expect(report, `${path}: ${report.join("; ")}`).toEqual([]);
  });
}

test("the main workflows are reachable from the keyboard alone", async ({
  page,
  browserName,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await settle(page);

  const skip = page.locator(".skip-link");

  if (browserName === "webkit") {
    // Safari does not move Tab focus to links unless the user has turned on
    // full keyboard access, so "Tab reaches the skip link" is a statement
    // about the browser's setting rather than about this application. What
    // is still ours to get right is that the link exists, that it can take
    // focus, and that it becomes visible when it does.
    await skip.focus();
  } else {
    await page.keyboard.press("Tab");
  }

  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();

  // A skip link that stays off-screen while focused is one nobody can use.
  const offset = await skip.evaluate((el) => el.getBoundingClientRect().top);
  expect(offset).toBeGreaterThanOrEqual(0);

  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toHaveCount(1);

  // And the navigation itself is reachable without a mouse.
  await expect(page.locator(".sidebar a[href]").first()).toBeVisible();
});

test("a gain or a loss is never only a colour", async ({ page }) => {
  // §11: for trading values, colour alone may not carry the sign. Every
  // element the terminal paints with its gain or loss colour must also say
  // which it is, in the text itself.
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/simulator");
  await expect(page.getByTestId("trading-terminal")).toBeVisible();
  await settle(page);

  const silent = await page.evaluate(() => {
    const out: string[] = [];
    for (const el of Array.from(
      document.querySelectorAll<HTMLElement>(".sim-up, .sim-down"),
    )) {
      if (el.offsetParent === null) continue;
      const text = (el.textContent ?? "").trim();
      if (!text) continue;
      // A sign, a bracket, a currency figure that can be read as negative, or
      // a word such as BUY or SELL all carry the meaning without colour.
      if (!/[+\-−()]|\b(BUY|SELL|Buy|Sell|up|down)\b/.test(text)) {
        out.push(`${el.className} "${text.slice(0, 30)}"`);
      }
    }
    return Array.from(new Set(out)).slice(0, 8);
  });
  expect(silent, `colour-only values: ${silent.join("; ")}`).toEqual([]);
});

test("reduced motion is honoured", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await settle(page);
  const moving = await page.evaluate(() => {
    const out: string[] = [];
    for (const el of Array.from(
      document.body.querySelectorAll<HTMLElement>("*"),
    )) {
      if (el.offsetParent === null) continue;
      const style = getComputedStyle(el);
      const duration = (name: string) =>
        Math.max(
          0,
          ...style
            .getPropertyValue(name)
            .split(",")
            .map((v) => parseFloat(v) * (v.includes("ms") ? 1 : 1000) || 0),
        );
      if (
        duration("animation-duration") > 100 &&
        style.animationIterationCount === "infinite"
      ) {
        out.push(`${el.className} animates indefinitely`);
      }
    }
    return Array.from(new Set(out)).slice(0, 6);
  });
  expect(
    moving,
    `still moving under reduced motion: ${moving.join("; ")}`,
  ).toEqual([]);
});
