import { describe, expect, it } from "vitest";
import { nav } from "@/app/layout/navigation";
import catalogue from "@content/labs/exercises.json";
import {
  countExercises,
  exerciseHref,
  exercisesForLesson,
  exercisesHref,
  filterExercises,
  LAB_IDS,
  LABS,
  labsForCourse,
  lessonLinks,
  MODE_IDS,
  MODES,
  readFilters,
  requestText,
  resolvePage,
  splitEndpoint,
} from "./exercises";
import type { ExerciseSummary } from "./types";

const summaries = catalogue.exercises.map((e): ExerciseSummary => ({
  id: e.id,
  lab: e.lab as ExerciseSummary["lab"],
  prd_item: e.prd_item,
  mode: e.mode as ExerciseSummary["mode"],
  title: e.title,
  estimated_minutes: e.estimated_minutes,
  prerequisites: e.prerequisites,
  verified: Boolean((e as { verified_by?: string }).verified_by),
}));

const params = (text: string) => new URLSearchParams(text);

describe("the labs and modes", () => {
  it("name every lab and mode the catalogue uses", () => {
    expect([...LAB_IDS].sort()).toEqual(
      catalogue.labs.map((lab) => lab.id).sort(),
    );
    expect([...MODE_IDS].sort()).toEqual(Object.keys(catalogue.modes).sort());
    // PRD §16's own names for the modes.
    expect(MODES).toEqual({
      guided: "Guided Lab",
      research: "Research Mode",
      challenge: "Challenge Mode",
    });
  });

  it("send each lab to a page the navigation lists", () => {
    const paths = new Set(nav.map((item) => item.path));
    for (const lab of LAB_IDS)
      expect(paths.has(LABS[lab].path), lab).toBe(true);
  });

  it("link to the list filtered by lab", () => {
    expect(exercisesHref()).toBe("/labs/exercises");
    expect(exercisesHref("risk-lab")).toBe("/labs/exercises?lab=risk-lab");
  });
});

describe("readFilters", () => {
  it("reads the lab, the mode and the search from the address", () => {
    expect(readFilters(params("lab=data-lab&mode=guided&q=Split"))).toEqual({
      lab: "data-lab",
      mode: "guided",
      q: "Split",
    });
    expect(readFilters(params(""))).toEqual({ lab: null, mode: null, q: "" });
  });

  it("ignores a lab or a mode that does not exist", () => {
    expect(readFilters(params("lab=simulator&mode=exam"))).toEqual({
      lab: null,
      mode: null,
      q: "",
    });
  });
});

describe("filterExercises", () => {
  it("keeps everything without a filter", () => {
    expect(filterExercises(summaries, readFilters(params("")))).toHaveLength(
      summaries.length,
    );
  });

  it("filters by lab and by mode", () => {
    const risk = filterExercises(
      summaries,
      readFilters(params("lab=risk-lab")),
    );
    expect(risk.length).toBeGreaterThan(0);
    expect(risk.every((e) => e.lab === "risk-lab")).toBe(true);
    const guided = filterExercises(
      summaries,
      readFilters(params("lab=risk-lab&mode=guided")),
    );
    expect(guided.map((e) => e.id)).toEqual(
      summaries
        .filter((e) => e.lab === "risk-lab" && e.mode === "guided")
        .map((e) => e.id),
    );
  });

  it("searches titles, ignoring case and surrounding space", () => {
    const found = filterExercises(
      summaries,
      readFilters(params("q=%20  twap ")),
    );
    expect(found.map((e) => e.id)).toEqual(["sim-twap"]);
    expect(
      filterExercises(summaries, readFilters(params("q=VaR&lab=data-lab"))),
    ).toEqual([]);
  });

  it("keeps the catalogue's order", () => {
    const ids = filterExercises(summaries, readFilters(params("mode=guided")));
    expect(ids.map((e) => e.id)).toEqual(
      summaries.filter((e) => e.mode === "guided").map((e) => e.id),
    );
  });
});

describe("countExercises", () => {
  it("counts what each filter would show, given the others", () => {
    const counts = countExercises(
      summaries,
      readFilters(params("lab=risk-lab&mode=guided")),
    );
    const risk = summaries.filter((e) => e.lab === "risk-lab");
    const guided = summaries.filter((e) => e.mode === "guided");
    expect(counts.total).toBe(summaries.length);
    expect(counts.shown).toBe(risk.filter((e) => e.mode === "guided").length);
    // A lab's count keeps the mode filter; a mode's count keeps the lab filter.
    expect(counts.byLab["risk-lab"]).toBe(counts.shown);
    expect(counts.byLab["data-lab"]).toBe(
      guided.filter((e) => e.lab === "data-lab").length,
    );
    expect(counts.allLabs).toBe(guided.length);
    expect(counts.byMode.research).toBe(
      risk.filter((e) => e.mode === "research").length,
    );
    expect(counts.allModes).toBe(risk.length);
  });

  it("applies the search to every count", () => {
    const counts = countExercises(summaries, readFilters(params("q=twap")));
    expect(counts.shown).toBe(1);
    expect(counts.byLab["market-simulator"]).toBe(1);
    expect(counts.byLab["risk-lab"]).toBe(0);
    expect(counts.byMode.guided).toBe(1);
    expect(counts.byMode.challenge).toBe(0);
  });
});

describe("lessonLinks", () => {
  it("resolves every prerequisite of every exercise to a lesson page and title", () => {
    for (const exercise of catalogue.exercises) {
      for (const link of lessonLinks(exercise.prerequisites)) {
        expect(link.path, `${exercise.id}: ${link.id}`).toBe(
          `/learn/${link.id}`,
        );
        expect(link.title, `${exercise.id}: ${link.id}`).toBeTruthy();
        expect(link.course, `${exercise.id}: ${link.id}`).toBeTruthy();
      }
    }
  });

  it("names a lesson with its own title and course", () => {
    const [link] = lessonLinks(["1.1"]);
    expect(link.id).toBe("1.1");
    expect(link.path).toBe("/learn/1.1");
    expect(link.title).toMatch(/\S/);
  });

  it("does not link a lesson the catalogue lacks", () => {
    expect(lessonLinks(["999.1"])).toEqual([
      { id: "999.1", path: null, title: null, course: null },
    ]);
  });
});

describe("resolvePage", () => {
  it("links a concrete page as it is, with its title", () => {
    expect(resolvePage("/data-lab/quality")).toEqual({
      pattern: "/data-lab/quality",
      to: "/data-lab/quality",
      concrete: true,
      label: "Financial Data Lab · Quality",
      placeholder: null,
    });
  });

  it("links a page with a parameter to the nearest page that exists", () => {
    // A literal link would open experiment ":experimentId" and fail.
    expect(resolvePage("/research/:experimentId")).toEqual({
      pattern: "/research/:experimentId",
      to: "/research",
      concrete: false,
      label: "Research Registry",
      placeholder: "experiment",
    });
  });

  it("resolves every page the exercises name", () => {
    for (const exercise of catalogue.exercises)
      for (const step of exercise.steps as { page?: string }[]) {
        if (!step.page) continue;
        const link = resolvePage(step.page);
        expect(link.to.includes(":"), step.page).toBe(false);
        expect(link.label, step.page).not.toMatch(/^Not found$/);
      }
  });
});

describe("splitEndpoint", () => {
  it("separates the method from the path", () => {
    expect(splitEndpoint("POST /api/v1/data/ingest")).toEqual({
      method: "POST",
      path: "/api/v1/data/ingest",
    });
    expect(splitEndpoint("/api/v1/x")).toEqual({
      method: "",
      path: "/api/v1/x",
    });
  });
});

describe("requestText", () => {
  it("prints the request line with its query and the body as JSON", () => {
    expect(
      requestText({
        endpoint: "GET /api/v1/risk/reports/compare",
        query: {
          ids: ["{report_id}", "{second_report_id}"],
          as_of: "2022-06-01",
        },
      }),
    ).toBe(
      "GET /api/v1/risk/reports/compare?ids={report_id}&ids={second_report_id}&as_of=2022-06-01",
    );
    expect(
      requestText({
        endpoint: "POST /api/v1/research/experiments",
        body: { title: "T", run: true },
      }),
    ).toBe(
      'POST /api/v1/research/experiments\n\n{\n  "title": "T",\n  "run": true\n}',
    );
  });

  it("keeps placeholders readable and encodes what would break the line", () => {
    expect(
      requestText({
        endpoint: "GET /api/v1/x",
        query: { runs: "{a},{b}", name: "two words&more", limit: 500 },
      }),
    ).toBe("GET /api/v1/x?runs={a},{b}&name=two%20words%26more&limit=500");
  });

  it("prints an uploaded file as the body, verbatim", () => {
    expect(
      requestText({
        endpoint: "POST /api/v1/data/ingest",
        content: "date,close\n2024-01-02,10\n",
      }),
    ).toBe("POST /api/v1/data/ingest\n\ndate,close\n2024-01-02,10");
  });

  it("is empty for a step without an endpoint", () => {
    expect(requestText({ endpoint: null })).toBe("");
  });
});

describe("exercises attached to courses and lessons", () => {
  const listing = {
    labs: catalogue.labs as unknown as Parameters<
      typeof labsForCourse
    >[0]["labs"],
    exercises: summaries,
  };

  it("lists, for a lesson, every exercise that names it as a prerequisite", () => {
    const lesson = summaries[0].prerequisites[0];
    const found = exercisesForLesson(listing, lesson);
    expect(found.length).toBeGreaterThan(0);
    expect(found.every((e) => e.prerequisites.includes(lesson))).toBe(true);
    expect(
      summaries.filter((e) => e.prerequisites.includes(lesson)).length,
    ).toBe(found.length);
    expect(exercisesForLesson(listing, "0.0")).toEqual([]);
  });

  it("orders them by lab, then PRD item", () => {
    const all = summaries.flatMap((e) => e.prerequisites);
    for (const lesson of new Set(all)) {
      const found = exercisesForLesson(listing, lesson);
      const keys = found.map((e) => LAB_IDS.indexOf(e.lab) * 100 + e.prd_item);
      expect(keys).toEqual([...keys].sort((a, b) => a - b));
    }
  });

  it("attaches each lab to its related courses and to courses whose lessons its exercises use", () => {
    for (const lab of catalogue.labs) {
      for (const course of lab.related_courses) {
        const found = labsForCourse(listing, course, []);
        expect(found.find((c) => c.lab.id === lab.id)?.related).toBe(true);
      }
    }
    const exercise = summaries[0];
    const lesson = exercise.prerequisites[0];
    const found = labsForCourse(listing, "no-such-course", [lesson]);
    const entry = found.find((c) => c.lab.id === exercise.lab);
    expect(entry?.related).toBe(false);
    expect(entry?.exercises.map((e) => e.id)).toContain(exercise.id);
    expect(labsForCourse(listing, "no-such-course", [])).toEqual([]);
  });

  it("links to an exercise's page", () => {
    expect(exerciseHref("a b")).toBe("/labs/exercises/a%20b");
  });
});
