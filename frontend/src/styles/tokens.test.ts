import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * The palette is a product requirement, not a preference, so it is tested.
 *
 * PRD §4.1 supplies starting colours and says to validate them for
 * accessibility; §11 targets WCAG 2.2 AA. Three of the starting values did not
 * reach AA for body text on the #F4F6F9 application background, so tokens.css
 * darkens them. This test is what stops them drifting back.
 */

const css = readFileSync(
  fileURLToPath(new URL("./tokens.css", import.meta.url)),
  "utf8",
);

/** Read one custom property out of a `:root` block. */
function token(name: string, theme: "light" | "dark"): string {
  const block =
    theme === "light"
      ? css.slice(css.indexOf(":root {"), css.indexOf(':root[data-theme="dark"]'))
      : css.slice(css.indexOf(':root[data-theme="dark"]'));
  const match = new RegExp(`\\n\\s*--${name}:\\s*(#[0-9a-fA-F]{3,8})\\s*;`).exec(
    block,
  );
  if (!match) throw new Error(`token --${name} not found in ${theme} theme`);
  return match[1];
}

function channels(hex: string): [number, number, number] {
  const full =
    hex.length === 4
      ? `#${hex[1]}${hex[1]}${hex[2]}${hex[2]}${hex[3]}${hex[3]}`
      : hex;
  return [1, 3, 5].map((i) => parseInt(full.slice(i, i + 2), 16) / 255) as [
    number,
    number,
    number,
  ];
}

function luminance(hex: string): number {
  const [r, g, b] = channels(hex).map((c) =>
    c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4),
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2.1 relative contrast, 1–21. */
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const AA_TEXT = 4.5;
const AA_LARGE = 3;

describe.each(["light", "dark"] as const)("%s theme", (theme) => {
  const t = (name: string) => token(name, theme);

  const textTokens = [
    "text",
    "secondary",
    "muted",
    "primary",
    "positive",
    "negative",
    "warning",
    "info",
  ];

  it.each(textTokens)("--%s reaches AA on the application background", (name) => {
    expect(contrast(t(name), t("bg"))).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it.each(textTokens)("--%s reaches AA on a panel surface", (name) => {
    expect(contrast(t(name), t("surface"))).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it.each(textTokens)("--%s reaches AA on a sunken surface", (name) => {
    expect(contrast(t(name), t("surface-sunken"))).toBeGreaterThanOrEqual(
      AA_TEXT,
    );
  });

  it("primary button label reaches AA against its fill", () => {
    expect(contrast(t("text-on-primary"), t("primary"))).toBeGreaterThanOrEqual(
      AA_TEXT,
    );
  });

  it.each([
    ["positive", "positive-soft"],
    ["negative", "negative-soft"],
    ["warning", "warning-soft"],
    ["info", "info-soft"],
  ])("--%s reaches AA on --%s", (fg, bg) => {
    expect(contrast(t(fg), t(bg))).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it("panel surfaces are distinguishable from the application background", () => {
    // Not a text requirement, but a shell whose panels do not separate reads as
    // one flat sheet, which is the opposite of the structure the PRD asks for.
    expect(contrast(t("surface"), t("bg"))).toBeGreaterThan(1.05);
  });

  it("the focus ring is visible against every surface", () => {
    // §11 requires a visible focus indicator; 3:1 is the non-text threshold.
    for (const surface of ["bg", "surface", "surface-sunken"]) {
      expect(contrast(t("focus-ring"), t(surface))).toBeGreaterThanOrEqual(
        AA_LARGE,
      );
    }
  });
});

describe("token hygiene", () => {
  it("defines every colour as a valid hex value", () => {
    const declarations = css.match(/--[a-z0-9-]+:\s*#[^;]+;/g) ?? [];
    expect(declarations.length).toBeGreaterThan(30);
    for (const declaration of declarations) {
      expect(declaration).toMatch(/#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8});$/);
    }
  });

  it("keeps the aliases the existing feature stylesheets still read", () => {
    // ~600 declarations across the feature stylesheets use these names. They
    // are what carries the new palette into pages this phase has not touched.
    for (const alias of ["accent", "accent-hover", "accent-light", "art-fill"]) {
      expect(css).toMatch(new RegExp(`--${alias}:\\s*var\\(--`));
    }
  });

  it("states a mono family for financial figures", () => {
    expect(css).toMatch(/--font-mono:[\s\S]*?IBM Plex Mono/);
    expect(css).toMatch(/font-variant-numeric:\s*tabular-nums/);
  });
});
