/**
 * The whole curriculum, lesson texts included, read straight from
 * `content/catalog/curriculum.json`.
 *
 * This module is for the unit tests, which check the content itself and run in
 * Node, where reading 5.4 MB costs nothing. Importing it from a page would put
 * every lesson of every course back into the entry bundle: pages use
 * `catalog.ts` for the index and `catalog-body.ts` for the lesson they need.
 */
import { createCatalog } from "@/features/learning/model/catalog-core";
import type { CaseStudy, Lesson, Track } from "@/features/learning/model/types";
import data from "@content/catalog/curriculum.json";

function codeLanguage(value: unknown): Lesson["codeLanguage"] {
  if (value === undefined || value === "python" || value === "c") return value;
  throw new Error(`Unsupported course language: ${String(value)}`);
}
function caseKind(value: unknown): CaseStudy["kind"] {
  if (
    value === "documented" ||
    value === "implementation" ||
    value === "illustrative"
  )
    return value;
  throw new Error(`Unsupported case kind: ${String(value)}`);
}
const COURSE_TYPES = [
  "core",
  "foundation",
  "specialization",
  "workshop",
  "capstone",
  "reference",
  "on-ramp",
] as const;
function courseType(value: unknown): Track["course_type"] {
  if (value === undefined) return undefined;
  if (
    typeof value === "string" &&
    (COURSE_TYPES as readonly string[]).includes(value)
  )
    return value as Track["course_type"];
  throw new Error(`Unsupported course type: ${String(value)}`);
}

const fullTracks: Track[] = data.map((track) => ({
  ...track,
  course_type: courseType(track.course_type),
  caseStudies: track.caseStudies.map((item) => ({
    ...item,
    kind: caseKind(item.kind),
  })),
  exams: track.exams.map((exam) => ({
    ...exam,
    questionCount: exam.questions.length,
  })),
  modules: track.modules.map((lesson) => ({
    ...lesson,
    exerciseCount: ("exercises" in lesson ? lesson.exercises : undefined)
      ? (lesson as { exercises: unknown[] }).exercises.length
      : 1,
    codeLanguage: codeLanguage(
      "codeLanguage" in lesson ? lesson.codeLanguage : undefined,
    ),
  })),
}));

const catalog = createCatalog(fullTracks);

export const { tracks, lessons, exams } = catalog;
export const { findLesson, lessonTrack, findExam, examTrack, trackLabel } =
  catalog;
