import { describe, expect, it } from "vitest";
import { localizeCatalog } from "../../vite-plugins/curriculum";
import { overlayText } from "./courses";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Course = Record<string, any>;

const english = (): Course[] => [
  {
    id: "c1",
    title: "Valuation",
    level: "Beginner",
    modules: [
      {
        id: "1.1",
        title: "Cash flows",
        code: "print('hi')",
        expectedOutput: "hi",
      },
    ],
    exams: [
      {
        id: "e1",
        title: "Checkpoint",
        questions: [{ options: ["Yes", "No"], answer: 1 }],
      },
    ],
    caseStudies: [],
  },
  {
    id: "c2",
    title: "Risk",
    level: "Advanced",
    modules: [{ id: "2.1", title: "VaR" }],
    exams: [],
    caseStudies: [],
  },
];

describe("localizeCatalog", () => {
  it("takes translated text but keeps ids, code, output and level", () => {
    const translated = english();
    translated[0].title = "評価";
    translated[0].level = "初級";
    translated[0].modules[0].title = "キャッシュフロー";
    translated[0].modules[0].code = "print('こんにちは')";
    translated[0].modules[0].expectedOutput = "こんにちは";
    translated[0].exams[0].questions[0].options = ["はい", "いいえ"];
    const [course] = localizeCatalog(english(), translated) as Course[];
    expect(course.title).toBe("評価");
    expect(course.level).toBe("Beginner");
    expect(course.modules[0]).toEqual({
      id: "1.1",
      title: "キャッシュフロー",
      code: "print('hi')",
      expectedOutput: "hi",
    });
    expect(course.exams[0].questions[0]).toEqual({
      options: ["はい", "いいえ"],
      answer: 1,
    });
  });

  it("keeps a course in English when its translation is missing or stale", () => {
    const stale = english();
    stale[0].title = "評価";
    stale[0].modules.push({ id: "1.2", title: "古い" });
    const result = localizeCatalog(english(), [stale[0]]);
    expect(result).toEqual(english());
  });
});

describe("overlayText", () => {
  it("writes strings into the existing objects", () => {
    const target = english();
    const lesson = target[0].modules[0];
    const source = english();
    source[0].modules[0].title = "Arus kas";
    overlayText(target, source);
    expect(lesson.title).toBe("Arus kas");
    expect(target[0].modules[0]).toBe(lesson);
  });

  it("skips an object whose id differs", () => {
    const target = english();
    const source = english().reverse();
    overlayText(target, source);
    expect(target[0].title).toBe("Valuation");
  });
});
