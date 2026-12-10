import { describe, expect, it } from "vitest";
import { breadcrumbsFor, nav, navGroups, pageTitleFor } from "./navigation";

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
    expect(breadcrumbsFor("/lab")).toEqual([
      { label: "Quantitative research" },
      { label: "Strategy lab", path: "/lab" },
    ]);
  });

  it("resolves a lesson through the section that owns it", () => {
    // /learn/1.1 is not a sidebar entry, but it belongs under Curriculum.
    expect(breadcrumbsFor("/learn/1.1")).toEqual([
      { label: "Learning" },
      { label: "Curriculum", path: "/curriculum" },
      { label: "Lesson" },
    ]);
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

  it("files the model registry under research, apart from experiments", () => {
    expect(breadcrumbsFor("/models")).toEqual([
      { label: "Quantitative research" },
      { label: "Model registry", path: "/models" },
    ]);
    expect(breadcrumbsFor("/models/m1")).toEqual([
      { label: "Quantitative research" },
      { label: "Model registry", path: "/models" },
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
