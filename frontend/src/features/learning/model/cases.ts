import type { CourseCases } from "@/features/learning/model/catalog-body";
import type {
  CaseStudy,
  Lesson,
  LessonMeta,
  Track,
} from "@/features/learning/model/types";

export const caseKindLabels: Record<CaseStudy["kind"], string> = {
  documented: "Documented event",
  implementation: "Practical implementation",
  illustrative: "Everyday scenario",
};

export function lessonCase(track: Track, lesson: Lesson) {
  return track.caseStudies.find((item) => item.id === lesson.realWorld.caseId);
}

/**
 * One link per case in the order the lessons teach them. It takes the course's
 * cases on their own, rather than a whole course, so a course page can list
 * them without downloading every lesson text.
 */
export function caseLessonLinks(
  modules: LessonMeta[],
  cases: CourseCases,
  part?: string,
) {
  const lessons =
    part === undefined
      ? modules
      : modules.filter((lesson) => lesson.part === part);
  const seen = new Set<string>();
  return lessons.flatMap((lesson) => {
    const item = cases.caseStudies.find(
      (study) => study.id === cases.caseIds[lesson.id],
    );
    if (!item || seen.has(item.id)) return [];
    seen.add(item.id);
    return [{ caseStudy: item, lessonId: lesson.id }];
  });
}

/** The same links for a course whose lesson bodies are already loaded. */
export function trackCaseLinks(track: Track, part?: string) {
  return caseLessonLinks(track.modules, courseCases(track), part);
}

/** The case view of a loaded course, in the shape the lazy chunk delivers. */
export function courseCases(track: Track): CourseCases {
  return {
    caseStudies: track.caseStudies,
    caseIds: Object.fromEntries(
      track.modules.map((lesson) => [lesson.id, lesson.realWorld.caseId]),
    ),
  };
}

export function caseNotebookPrompt(lesson: Lesson, item: CaseStudy) {
  return [
    `Real-world case: ${item.title}`,
    `Module ${lesson.id}: ${lesson.title}`,
    `${item.setting} · ${item.period}`,
    `Context: ${item.context}`,
    item.boundary,
    `Task: ${lesson.realWorld.task}`,
    `References:\n${item.references.map((ref) => `${ref.title}\n${ref.url}\nSupports: ${ref.scope}`).join("\n\n")}`,
    "My calculation or implementation:\n",
    "Evidence, assumptions, and limitations:\n",
    "My conclusion and next check:\n",
  ].join("\n\n");
}
