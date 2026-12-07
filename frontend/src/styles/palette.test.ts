import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * One palette, enforced (PRD §13.2, §4).
 *
 * A feature that writes its own hex value is a feature whose colour stops
 * following the theme, stops being contrast-checked by `tokens.test.ts`, and
 * drifts from everything around it. This walks every stylesheet under
 * `src/features` and `src/design-system` and fails on a literal colour.
 *
 * Three exemptions, each deliberate and each named here rather than silently
 * skipped. If a fourth is ever needed, the argument for it belongs in this
 * list, where a reviewer will see it.
 */
const ROOT = resolve(__dirname, "..");

type Exemption = {
  file: string;
  why: string;
  /** Only declarations whose property matches may hold a literal colour. */
  only?: RegExp;
};

const EXEMPT: Exemption[] = [
  {
    file: "features/certifications/certifications.css",
    why:
      "The printed certificate is a document, not application chrome. Its " +
      "cream and sage are the paper and the seal, and they must not change " +
      "when the interface theme does — a certificate exported in dark mode " +
      "is still a certificate.",
  },
  {
    file: "features/research/experiment-detail.css",
    why:
      "The --xd-div-* ramp encodes magnitude and direction in a scatter of " +
      "effect sizes. A diverging scale has to be perceptually even end to " +
      "end, which no semantic token can promise, and the three chart " +
      "neutrals beside it belong to the same drawing.",
    // Scoped: the rest of the file is held to the rule like any other.
    only: /^--xd-(div-[a-z0-9-]+|context|baseline|zero)$/,
  },
];

/**
 * Literal colours in a stylesheet, as (property, hex) pairs, so an exemption
 * can be scoped to the declarations it was written for rather than waved over
 * a whole file.
 */
function literals(css: string): { property: string; hex: string }[] {
  const out: { property: string; hex: string }[] = [];
  for (const [, property, value] of css.matchAll(
    /([-a-zA-Z]+)\s*:\s*([^;{}]*#[0-9a-fA-F]{3,8}[^;{}]*)[;}]/g,
  )) {
    for (const hex of value.match(/#[0-9a-fA-F]{3,8}/g) ?? []) {
      out.push({ property, hex });
    }
  }
  return out;
}

function stylesheets(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    if (statSync(path).isDirectory()) out.push(...stylesheets(path));
    else if (entry.endsWith(".css")) out.push(path);
  }
  return out;
}

/** `#fff` on a saturated fill is the one literal a component may still use. */
const WHITE_ON_FILL = /^#(fff|ffffff)$/i;

describe("the feature stylesheets use the token layer", () => {
  const files = [
    ...stylesheets(join(ROOT, "features")),
    ...stylesheets(join(ROOT, "design-system")),
  ].map((path) => relative(ROOT, path));

  it("finds the stylesheets it is meant to check", () => {
    expect(files.length).toBeGreaterThan(5);
    expect(files).toContain("features/simulator/simulator.css");
    expect(files).toContain("design-system/design-system.css");
  });

  for (const file of files) {
    const exemption = EXEMPT.find((e) => e.file === file);
    it(`${file} declares no colour of its own`, () => {
      const css = readFileSync(join(ROOT, file), "utf8");
      const found = literals(css).filter(({ hex }) => !WHITE_ON_FILL.test(hex));
      if (exemption) {
        // An exemption is a statement that this file has literals on purpose.
        // If it stops having them, the exemption should go, so that is a
        // failure too.
        expect(
          found.length,
          `${file} is exempt (${exemption.why}) but has no literal colours left — remove the exemption`,
        ).toBeGreaterThan(0);
      }
      const offending = exemption?.only
        ? found.filter(({ property }) => !exemption.only!.test(property))
        : exemption
          ? []
          : found;
      expect(
        offending.map(({ property, hex }) => `${property}: ${hex}`),
        `${file} declares its own colours. ` +
          `Use a token from styles/tokens.css, or widen the exemption in palette.test.ts and say why.`,
      ).toEqual([]);
    });
  }
});

describe("the exemption list stays honest", () => {
  it("names only files that exist", () => {
    for (const { file } of EXEMPT) {
      expect(() => readFileSync(join(ROOT, file), "utf8"), file).not.toThrow();
    }
  });

  it("gives a reason for each", () => {
    for (const { file, why } of EXEMPT) {
      expect(why.length, file).toBeGreaterThan(60);
    }
  });
});

/**
 * `styles/global.css` is not held to the rule yet.
 *
 * Most of what is left there is the course artwork — the beiges and olives
 * behind the track cards — which is illustration rather than brand colour and
 * is deliberately exempt, as `docs/DESIGN_SYSTEM.md` says. The rest has not
 * been sorted from it one declaration at a time. A budget makes the number
 * visible and keeps it falling: it may go down freely, and cannot go up
 * without a reviewer being asked why.
 */
describe("global.css literal-colour budget", () => {
  const BUDGET = 69;

  it(`holds at or under ${BUDGET} literal colours`, () => {
    const css = readFileSync(join(ROOT, "styles/global.css"), "utf8");
    const count = (css.match(/#[0-9a-fA-F]{3,8}\b/g) ?? []).length;
    expect(
      count,
      count > BUDGET
        ? `global.css gained literal colours (${count} > ${BUDGET}). Use a token.`
        : `global.css is down to ${count}; lower BUDGET to ${count} so it cannot climb back.`,
    ).toBeLessThanOrEqual(BUDGET);
  });
});
