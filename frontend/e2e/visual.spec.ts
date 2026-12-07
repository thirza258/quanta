import { expect, test } from "@playwright/test";

/**
 * Visual regression and responsive coverage (PRD §16).
 *
 * Two jobs. First, a screenshot of each key route at each breakpoint the PRD
 * names, so a redesign phase can be compared against the one before it rather
 * than described. Second, the responsive rules that are acceptance criteria in
 * their own right (§7.4, §15): no page-level horizontal scrolling, no text
 * below the 12px floor, and a visible focus indicator.
 *
 * Screenshots are written on the first run and compared afterwards. Refresh
 * them deliberately with `npx playwright test e2e/visual.spec.ts -u` when a
 * phase is finished and its result has been looked at, never to silence a
 * diff that has not been understood.
 */

const BREAKPOINTS = [
  { name: "mobile-sm", width: 320, height: 720 },
  { name: "mobile", width: 375, height: 812 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1024, height: 800 },
  { name: "desktop-lg", width: 1440, height: 900 },
  { name: "desktop-xl", width: 1920, height: 1080 },
] as const;

const ROUTES = [
  { name: "dashboard", path: "/" },
  // "/learn" is not a route: only "/learn/:lessonId" is, so it fell through
  // to the catch-all and this suite screenshotted a not-found page for four
  // phases. The curriculum lives at "/curriculum", as navigation.ts says.
  { name: "curriculum", path: "/curriculum" },
  { name: "lesson", path: "/learn/0.1" },
  {
    name: "simulator",
    path: "/simulator",
    // The terminal draws a live chart on a canvas and prints a running clock.
    // Both differ between two runs a second apart, so a screenshot of them
    // reports noise rather than change. They are masked; everything around
    // them — the panel layout this suite exists to watch — is still compared,
    // and the overflow assertion below covers the whole page either way.
    mask: ["canvas", ".sim-clock", ".sim-last-price", ".sim-quote"],
  },
  { name: "research", path: "/research" },
] as const;

/** Let fonts and the chart canvas settle so a screenshot is reproducible. */
async function settle(page: import("@playwright/test").Page) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(250);
}

for (const route of ROUTES) {
  for (const bp of BREAKPOINTS) {
    test(`${route.name} renders at ${bp.name} (${bp.width}px)`, async ({
      page,
    }) => {
      await page.setViewportSize({ width: bp.width, height: bp.height });
      await page.goto(route.path);
      await settle(page);

      // §15: no unintended page-level horizontal scrolling at any width.
      const overflow = await page.evaluate(() => {
        const el = document.documentElement;
        return el.scrollWidth - el.clientWidth;
      });
      expect(
        overflow,
        `${route.name} scrolls horizontally by ${overflow}px at ${bp.width}px`,
      ).toBeLessThanOrEqual(1);

      const mask = ("mask" in route ? route.mask : []).map((selector) =>
        page.locator(selector),
      );
      // 0.02 was too loose to be useful: it let a whole breadcrumb trail
      // change on a 320px shot pass unnoticed for two phases. 0.005 of a
      // 320x720 screenshot is about 1,150 pixels, which still absorbs font
      // antialiasing but not a changed line of text.
      await expect(page).toHaveScreenshot(`${route.name}-${bp.name}.png`, {
        fullPage: false,
        maxDiffPixelRatio: 0.005,
        animations: "disabled",
        mask,
      });
    });
  }
}

test("both themes render the shell consistently", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const theme of ["light", "dark"] as const) {
    await page.goto("/");
    await page.evaluate((value) => {
      document.documentElement.dataset.theme = value;
      localStorage.setItem("quanta-theme", value);
    }, theme);
    await settle(page);
    await expect(page).toHaveScreenshot(`shell-${theme}.png`, {
      maxDiffPixelRatio: 0.005,
      animations: "disabled",
    });
  }
});

/**
 * Every visible element whose own text renders below the 12px floor (§3.2).
 *
 * Measured on the rendered page rather than read off the stylesheet, so a
 * cascade that shrinks text is caught too. KaTeX sets its own sub- and
 * superscript sizes from the maths, and anything inside `aria-hidden` is
 * decoration by declaration, so neither is held to the floor.
 */
async function smallText(page: import("@playwright/test").Page) {
  return page.evaluate(() => {
    const offenders: string[] = [];
    for (const el of Array.from(
      document.body.querySelectorAll<HTMLElement>("*"),
    )) {
      const text = Array.from(el.childNodes)
        .filter((n) => n.nodeType === Node.TEXT_NODE)
        .map((n) => n.textContent?.trim() ?? "")
        .join("");
      if (!text) continue;
      const style = getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none") continue;
      if (!el.getClientRects().length) continue;
      if (el.closest(".katex, .katex-display")) continue;
      if (el.closest('[aria-hidden="true"]')) continue;
      const size = parseFloat(style.fontSize);
      if (size > 0 && size < 11.5) {
        offenders.push(
          `${el.tagName.toLowerCase()}#${el.id}.${el.className} ${size}px "${text.slice(0, 40)}" parent=${el.parentElement?.className ?? ""}`,
        );
      }
    }
    return offenders.slice(0, 10);
  });
}

const FLOOR_ROUTES = [
  "/",
  "/curriculum",
  "/learn/0.1",
  "/research",
  "/simulator",
] as const;

for (const route of FLOOR_ROUTES) {
  test(`no meaningful text falls below the 12px floor on ${route}`, async ({
    page,
  }) => {
    // §3.2 rule 1. Measured on the rendered page rather than read off the
    // stylesheet, so a cascade that shrinks text is caught too.
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(route);
    await settle(page);
    const tooSmall = await smallText(page);
    expect(tooSmall, `text below 12px: ${tooSmall.join("; ")}`).toEqual([]);
  });
}

test("keyboard focus is always visible", async ({ page }) => {
  // §11: a visible focus indicator on every interactive element.
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await settle(page);
  for (let i = 0; i < 8; i += 1) {
    await page.keyboard.press("Tab");
    const visible = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || el === document.body) return true;
      const style = getComputedStyle(el);
      const ring =
        (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) ||
        style.boxShadow !== "none";
      return ring;
    });
    expect(visible, `element ${i} focused with no visible ring`).toBe(true);
  }
});

/**
 * The terminal hides most of itself behind tabs, so a single page load shows
 * the floor check perhaps a third of its text. This walks every side tab and
 * every bottom-panel tab, measuring each in turn.
 */
test("the terminal holds the 12px floor on every panel", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/simulator");
  await expect(page.getByTestId("trading-terminal")).toBeVisible();
  await settle(page);

  const panels = ["Watchlist", "News", "Desk", "Trade", "Drawings"];
  for (const panel of panels) {
    await page
      .locator(".sim-sidebar-tabs")
      .getByText(panel, { exact: true })
      .click();
    await page.waitForTimeout(120);
    const offenders = await smallText(page);
    expect(
      offenders,
      `${panel} panel below 12px: ${offenders.join("; ")}`,
    ).toEqual([]);
  }

  const tabs = [
    "Positions",
    "Open orders",
    "Trade history",
    "Order history",
    "Performance",
    "Company",
  ];
  for (const name of tabs) {
    await page
      .getByRole("tab", { name: new RegExp(`^${name}`) })
      .first()
      .click();
    await page.waitForTimeout(150);
    const offenders = await smallText(page);
    expect(
      offenders,
      `${name} tab below 12px: ${offenders.join("; ")}`,
    ).toEqual([]);
  }
});

/**
 * `.trading-terminal` is `overflow: hidden`, so the page-level horizontal
 * scroll assertion cannot see text clipped inside it. This finds any element
 * whose own text is wider than the box drawing it and that has not opted into
 * an ellipsis — the signature of a label that outgrew a fixed-height bar.
 */
test("no terminal label is clipped without an ellipsis", async ({ page }) => {
  for (const width of [375, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/simulator");
    await expect(page.getByTestId("trading-terminal")).toBeVisible();
    await settle(page);
    const clipped = await page.evaluate(() => {
      const out: string[] = [];
      const root = document.querySelector(".trading-terminal");
      if (!root) return out;
      for (const el of Array.from(root.querySelectorAll<HTMLElement>("*"))) {
        const text = Array.from(el.childNodes)
          .filter((n) => n.nodeType === Node.TEXT_NODE)
          .map((n) => n.textContent?.trim() ?? "")
          .join("");
        if (!text) continue;
        const style = getComputedStyle(el);
        if (style.visibility === "hidden" || style.display === "none") continue;
        if (!el.getClientRects().length) continue;
        if (style.textOverflow === "ellipsis") continue;
        if (style.overflowX === "auto" || style.overflowX === "scroll")
          continue;
        if (el.scrollWidth - el.clientWidth > 1 && el.clientWidth > 0) {
          out.push(
            `${el.className} "${text.slice(0, 30)}" ${el.clientWidth}<${el.scrollWidth}`,
          );
        }
      }
      return out.slice(0, 8);
    });
    expect(clipped, `clipped at ${width}px: ${clipped.join("; ")}`).toEqual([]);
  }
});
