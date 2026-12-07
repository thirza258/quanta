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
const ROUTES = nav
  .map((item) => item.path)
  .filter((path) => path !== "/simulator");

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
