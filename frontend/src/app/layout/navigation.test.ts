import { describe, expect, it } from "vitest";
import {
  breadcrumbsFor,
  nav,
  navGroups,
  pageTitleFor,
  riskSections,
  dataLabSections,
  workbenchSections,
} from "./navigation";

/** PRD §11.2, "Research Platform", in this order. */
const PLATFORM = [
  ["/curriculum", "Curriculum"],
  ["/simulator", "Trading Simulator"],
  ["/data-lab", "Financial Data Lab"],
  ["/workbench", "Research Workbench"],
  ["/risk", "Risk Management Lab"],
  ["/research", "Research Registry"],
  ["/models", "Model Registry"],
];

describe("navigation model", () => {
  it("places every item in a declared group", () => {
    const ids = new Set(navGroups.map((group) => group.id));
    for (const item of nav) expect(ids.has(item.group)).toBe(true);
  });

  it("lists each route once", () => {
    const paths = nav.map((item) => item.path);
    expect(new Set(paths).size).toBe(paths.length);
  });

  it("keeps the entries that used to be pasted in below the groups", () => {
    // They were hand-written markup under a hardcoded "RESOURCES" heading.
    for (const path of ["/library", "/resources", "/methodology"]) {
      const item = nav.find((entry) => entry.path === path);
      expect(item, `${path} is missing from the navigation`).toBeDefined();
      expect(item!.group).toBe("knowledge");
    }
  });

  it("lists the PRD §11.2 research platform entries, in order", () => {
    const top = nav.filter((item) => item.group === "platform" && !item.parent);
    expect(top.map((item) => [item.path, item.label])).toEqual(PLATFORM);
    expect(navGroups.find((group) => group.id === "platform")?.label).toBe(
      "RESEARCH PLATFORM",
    );
  });

  it("keeps the platform group directly after the overview", () => {
    expect(navGroups.map((group) => group.id).slice(0, 2)).toEqual([
      "overview",
      "platform",
    ]);
  });

  it("nests the market simulator and the course map under their parents", () => {
    const market = nav.find((item) => item.path === "/simulator/markets");
    expect(market?.label).toBe("Market Simulator");
    expect(market?.parent).toBe("/simulator");
    expect(nav.find((item) => item.path === "/course-map")?.parent).toBe(
      "/curriculum",
    );
    // PRD §16: the labs' exercises are practical modules of the curriculum,
    // so they sit with it rather than as a ninth top-level entry.
    const exercises = nav.find((item) => item.path === "/labs/exercises");
    expect(exercises?.label).toBe("Lab exercises");
    expect(exercises?.parent).toBe("/curriculum");
    expect(exercises?.group).toBe("platform");
    // A child comes straight after its parent (or a sibling), never elsewhere.
    for (const child of nav.filter((item) => item.parent)) {
      const index = nav.indexOf(child);
      const before = nav[index - 1];
      expect(
        before.path === child.parent || before.parent === child.parent,
        `${child.path} is not next to ${child.parent}`,
      ).toBe(true);
      expect(nav.find((item) => item.path === child.parent)?.group).toBe(
        child.group,
      );
    }
  });

  it("keeps every entry that was in the sidebar before the restructure", () => {
    // /lab became the Research Workbench hub's Sandbox tab (labs M15B): the
    // route redirects there, and the hub's entry claims it for the trail.
    expect(nav.find((item) => item.owns?.includes("/lab"))?.path).toBe(
      "/workbench",
    );
    for (const path of [
      "/",
      "/curriculum",
      "/course-map",
      "/simulator",
      "/research",
      "/models",
      "/workbench",
      "/experiments",
      "/data-lab",
      "/notebook",
      "/certifications",
      "/resources",
      "/library",
      "/methodology",
    ])
      expect(
        nav.some((item) => item.path === path),
        path,
      ).toBe(true);
    // The e2e suite follows this link by name.
    expect(nav.find((item) => item.path === "/experiments")?.label).toBe(
      "Saved experiments",
    );
  });

  it("groups items in sidebar order, without interleaving", () => {
    const order = nav.map((item) => item.group);
    const seen = new Set<string>();
    let previous = "";
    for (const group of order) {
      if (group !== previous) {
        expect(seen.has(group), `${group} appears in two places`).toBe(false);
        seen.add(group);
        previous = group;
      }
    }
  });
});

describe("breadcrumbsFor", () => {
  it("shows the overview on its own", () => {
    expect(breadcrumbsFor("/")).toEqual([{ label: "Overview" }]);
  });

  it("names the group before the page", () => {
    expect(breadcrumbsFor("/workbench")).toEqual([
      { label: "Research platform" },
      { label: "Research Workbench", path: "/workbench" },
    ]);
  });

  it("names the workbench tabs in title case, in the trail and the tab title", () => {
    expect(breadcrumbsFor("/workbench/studies")).toEqual([
      { label: "Research platform" },
      { label: "Research Workbench", path: "/workbench" },
      { label: "Studies" },
    ]);
    expect(breadcrumbsFor("/workbench/walk-forward").at(-1)).toEqual({
      label: "Walk-Forward",
    });
    expect(pageTitleFor("/workbench/sandbox")).toBe("Sandbox");
    expect(pageTitleFor("/workbench/comparisons")).toBe("Comparisons");
    expect(pageTitleFor("/workbench")).toBe("Research Workbench");
    for (const [path, label] of workbenchSections.slice(1))
      expect(pageTitleFor(`/workbench/${path}`)).toBe(label);
    // An old link keeps its trail while it redirects.
    expect(breadcrumbsFor("/lab").at(-1)).toEqual({
      label: "Research Workbench",
      path: "/workbench",
    });
  });

  it("resolves a lesson through the section that owns it", () => {
    // /learn/1.1 is not a sidebar entry, but it belongs under Curriculum.
    expect(breadcrumbsFor("/learn/1.1")).toEqual([
      { label: "Research platform" },
      { label: "Curriculum", path: "/curriculum" },
      { label: "Lesson" },
    ]);
  });

  it("title-cases sub-pages, in the trail and in the tab title", () => {
    // The trail used to read "explorer", and the tab "explorer · Quanta".
    expect(breadcrumbsFor("/data-lab/explorer")).toEqual([
      { label: "Research platform" },
      { label: "Financial Data Lab", path: "/data-lab" },
      { label: "Explorer" },
    ]);
    expect(pageTitleFor("/data-lab/point-in-time")).toBe("Point in time");
    expect(pageTitleFor("/data-lab/versions")).toBe("Versions & diff");
    expect(pageTitleFor("/data-lab/actions")).toBe("Corporate actions");
    expect(pageTitleFor("/risk/monte-carlo")).toBe("Monte Carlo");
    expect(pageTitleFor("/risk/stress")).toBe("Stress testing");
    // A path no one declared still starts with a capital.
    expect(pageTitleFor("/data-lab/something-new")).toBe("Something new");
    expect(pageTitleFor("/privacy")).toBe("Privacy");
  });

  it("declares a label for every lab tab", () => {
    for (const [, label] of [
      ...dataLabSections,
      ...riskSections,
      ...workbenchSections,
    ])
      expect(label.charAt(0)).toBe(label.charAt(0).toUpperCase());
    expect(riskSections.map(([path]) => path)).toEqual([
      "",
      "summary",
      "factors",
      "stress",
      "monte-carlo",
      "liquidity",
      "counterparty",
      "reports",
    ]);
  });

  it("files the market simulator under the trading simulator", () => {
    expect(breadcrumbsFor("/simulator/markets")).toEqual([
      { label: "Research platform" },
      { label: "Trading Simulator", path: "/simulator" },
      { label: "Market Simulator", path: "/simulator/markets" },
    ]);
    expect(breadcrumbsFor("/simulator/markets/abc-123")).toEqual([
      { label: "Research platform" },
      { label: "Trading Simulator", path: "/simulator" },
      { label: "Market Simulator", path: "/simulator/markets" },
      { label: "Simulation" },
    ]);
    // The paper-trading terminal keeps its own trail.
    expect(breadcrumbsFor("/simulator")).toEqual([
      { label: "Research platform" },
      { label: "Trading Simulator", path: "/simulator" },
    ]);
  });

  it("files the lab exercises under the curriculum, one exercise as a sub-page", () => {
    expect(breadcrumbsFor("/labs/exercises")).toEqual([
      { label: "Research platform" },
      { label: "Curriculum", path: "/curriculum" },
      { label: "Lab exercises", path: "/labs/exercises" },
    ]);
    // Not the slug ("Sim twap"): every exercise is "Exercise", as every
    // experiment is "Experiment".
    expect(breadcrumbsFor("/labs/exercises/sim-twap")).toEqual([
      { label: "Research platform" },
      { label: "Curriculum", path: "/curriculum" },
      { label: "Lab exercises", path: "/labs/exercises" },
      { label: "Exercise" },
    ]);
    expect(pageTitleFor("/labs/exercises")).toBe("Lab exercises");
    expect(pageTitleFor("/labs/exercises/data-duplicates")).toBe("Exercise");
  });

  it("distinguishes a new experiment from an existing one", () => {
    expect(breadcrumbsFor("/research/new").at(-1)).toEqual({
      label: "New experiment",
    });
    expect(breadcrumbsFor("/research/abc123").at(-1)).toEqual({
      label: "Experiment",
    });
    expect(breadcrumbsFor("/research/compare").at(-1)).toEqual({
      label: "Compare",
    });
  });

  it("files the artifact explorer and the reproducibility report under the research registry", () => {
    const explorer = nav.find((item) => item.path === "/research/artifacts");
    expect(explorer?.label).toBe("Artifact Explorer");
    expect(explorer?.parent).toBe("/research");
    expect(breadcrumbsFor("/research/artifacts")).toEqual([
      { label: "Research platform" },
      { label: "Research Registry", path: "/research" },
      { label: "Artifact Explorer", path: "/research/artifacts" },
    ]);
    // Title case, as a page name.
    expect(breadcrumbsFor("/research/runs/r1/report")).toEqual([
      { label: "Research platform" },
      { label: "Research Registry", path: "/research" },
      { label: "Reproducibility Report" },
    ]);
    expect(pageTitleFor("/research/runs/r1/report")).toBe(
      "Reproducibility Report",
    );
    // An experiment is still an experiment.
    expect(pageTitleFor("/research/abc123")).toBe("Experiment");
  });

  it("files the model registry under research, apart from experiments", () => {
    expect(breadcrumbsFor("/models")).toEqual([
      { label: "Research platform" },
      { label: "Model Registry", path: "/models" },
    ]);
    expect(breadcrumbsFor("/models/m1")).toEqual([
      { label: "Research platform" },
      { label: "Model Registry", path: "/models" },
      { label: "Model" },
    ]);
    expect(pageTitleFor("/models/m1/compare")).toBe("Compare versions");
  });

  it("does not claim an unknown page is the reference library", () => {
    // The old code guessed down a chain of prefixes and called anything it
    // did not recognise the reference library, including a 404.
    const crumbs = breadcrumbsFor("/nonsense");
    expect(crumbs.at(-1)?.label).not.toBe("Reference library");
    expect(crumbs[0]).toEqual({ label: "Workspace", path: "/" });
  });

  it("links every ancestor and marks only the last as the page", () => {
    const crumbs = breadcrumbsFor("/exams/final-1");
    expect(crumbs.length).toBeGreaterThan(1);
    expect(crumbs.at(-1)?.path).toBeUndefined();
    expect(crumbs[1]?.path).toBe("/curriculum");
  });

  it("gives every sidebar route a trail ending in its own label", () => {
    for (const item of nav) {
      if (item.path === "/") continue;
      expect(pageTitleFor(item.path)).toBe(item.label);
    }
  });
});
