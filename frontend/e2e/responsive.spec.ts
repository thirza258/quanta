import { expect, test } from "@playwright/test";
import { nav } from "../src/app/layout/navigation";

/**
 * Responsive and touch coverage (PRD §7, §15).
 *
 * The visual suite screenshots five routes. This one makes no pictures and
 * covers every route in the navigation model at the three widths where a
 * desktop layout is most likely to break, asserting the two rules that are
 * acceptance criteria rather than taste: nothing scrolls the page sideways,
 * and no standalone control is too small to hit with a thumb.
 *
 * The simulator is excluded: it is a dedicated terminal with its own shell,
 * its own mobile tab bar and its own checks in `visual.spec.ts`.
 */
const WIDTHS = [320, 375, 768] as const;
const ROUTES = [
  ...nav.map((item) => item.path).filter((path) => path !== "/simulator"),
  // Sub-routes are not in the navigation model, so nothing here covered them,
  // and a "Continue to …" button with a sentence for a label pushed a course
  // page 44px sideways at 390px before anyone noticed. One page of each shape:
  // a book course, a long-titled course, and a lesson.
  "/curriculum/security-analysis",
  "/curriculum/stock-bots",
  "/learn/0.8",
  // The Research Workbench's tabs other than its overview (labs M15B); the
  // sandbox is the old /lab. A fresh guest has no runs, so these measure the
  // empty states; labs.spec.ts measures the tables with a study in them.
  "/workbench/studies",
  "/workbench/walk-forward",
  "/workbench/comparisons",
  "/workbench/sandbox",
  // The Data Lab's stream pages (labs item 11): the designer's editor and graph,
  // and the monitor's empty state; labs.spec.ts measures the monitor with a run.
  "/data-lab/pipelines",
  "/data-lab/streams",
];

/**
 * WCAG 2.2 §2.5.8 asks for a 24×24 CSS-pixel target, and exempts a link whose
 * target is inline in a sentence — a word in a paragraph cannot be made
 * square without breaking the line. So only controls that lay themselves out
 * as a box of their own are measured.
 */
function undersized(page: import("@playwright/test").Page) {
  return page.evaluate(() => {
    const out: string[] = [];
    const selector =
      "a, button, input, select, textarea, [role=button], [role=tab], summary";
    for (const el of Array.from(
      document.body.querySelectorAll<HTMLElement>(selector),
    )) {
      const style = getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none") continue;
      if (style.display === "inline" || style.display === "contents") continue;
      // Monaco's `textarea.inputarea` is not a control the user aims at: it
      // is the hidden proxy the editor keeps under the caret to receive
      // keystrokes. The editor surface around it is the target.
      if (el.classList.contains("inputarea")) continue;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      if (r.width < 24 || r.height < 24) {
        out.push(
          `${el.tagName.toLowerCase()}.${el.className} ${Math.round(r.width)}x${Math.round(r.height)} "${(el.textContent || el.getAttribute("aria-label") || "").trim().slice(0, 28)}"`,
        );
      }
    }
    return Array.from(new Set(out)).slice(0, 8);
  });
}

for (const path of ROUTES) {
  for (const width of WIDTHS) {
    test(`${path} fits and stays tappable at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 812 });
      await page.goto(path);
      await page.waitForLoadState("networkidle").catch(() => {});
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(200);

      const overflow = await page.evaluate(() => {
        const el = document.documentElement;
        return el.scrollWidth - el.clientWidth;
      });
      expect(
        overflow,
        `${path} scrolls sideways by ${overflow}px at ${width}px`,
      ).toBeLessThanOrEqual(1);

      const small = await undersized(page);
      expect(
        small,
        `${path} at ${width}px has controls under 24px: ${small.join("; ")}`,
      ).toEqual([]);
    });
  }
}

/**
 * The `(pointer: coarse)` and `(hover: none)` rules, exercised.
 *
 * Playwright's desktop Chrome is a fine pointer with hover, so the 44px
 * minimums and the always-visible watchlist controls were shipped untested.
 * This context reports itself as a touch device, which is what those queries
 * actually key on.
 */
test.describe("on a touch device", () => {
  test.use({
    hasTouch: true,
    isMobile: true,
    viewport: { width: 390, height: 844 },
  });

  test("the coarse-pointer rules are the ones in force", async ({ page }) => {
    await page.goto("/curriculum");
    await page.waitForLoadState("networkidle").catch(() => {});
    const media = await page.evaluate(() => ({
      coarse: matchMedia("(pointer: coarse)").matches,
      noHover: matchMedia("(hover: none)").matches,
    }));
    // If this fails the two assertions below prove nothing, so it is checked
    // first and on its own.
    expect(media).toEqual({ coarse: true, noHover: true });
  });

  test("navigation and tab controls reach 44px", async ({ page }) => {
    await page.goto("/curriculum");
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.getByLabel("Open navigation").click();
    await page.waitForTimeout(250);
    const short = await page.evaluate(() => {
      const out: string[] = [];
      for (const el of Array.from(
        document.querySelectorAll<HTMLElement>(".nav-item, .tabs > button"),
      )) {
        const r = el.getBoundingClientRect();
        if (!r.height) continue;
        if (r.height < 44) {
          out.push(
            `${el.className} ${Math.round(r.width)}x${Math.round(r.height)} "${(el.textContent ?? "").trim().slice(0, 24)}"`,
          );
        }
      }
      return out.slice(0, 8);
    });
    expect(short, `under 44px on a touch device: ${short.join("; ")}`).toEqual(
      [],
    );
  });

  test("the watchlist's row controls do not hide behind hover", async ({
    page,
  }) => {
    await page.goto("/simulator");
    await expect(page.getByTestId("trading-terminal")).toBeVisible();
    await page
      .locator(".sim-mobile-nav")
      .getByText("Watchlist", { exact: true })
      .click();
    await page.waitForTimeout(400);
    const first = page.locator(".sim-watchlist-edit").first();
    await expect(first).toBeVisible();
    expect(
      await first.evaluate((el) => getComputedStyle(el).opacity),
      "a control revealed only on :hover is unreachable on a touch screen",
    ).toBe("1");
  });
});

/**
 * Every navigation entry has to be reachable (§15, "Navigation works on all
 * screen sizes"). The sidebar gained a sixth group in Phase 2, and on a short
 * laptop the last of them now starts below the fold — which is fine, because
 * the list scrolls, and is only fine for as long as it keeps scrolling.
 */
test("every navigation entry can be reached on a short screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 700 });
  await page.goto("/");
  await page.waitForLoadState("networkidle").catch(() => {});
  const last = nav[nav.length - 1];
  const link = page.locator(`.sidebar a[href="${last.path}"]`);
  await expect(link).toHaveCount(1);
  await link.scrollIntoViewIfNeeded();
  await expect(link).toBeInViewport();
  await link.click();
  await expect(page).toHaveURL(new RegExp(`${last.path}$`));
});
