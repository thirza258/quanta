/**
 * Downloads the parts of a course that only its own pages need: lesson texts,
 * exam questions, case studies, the curriculum search text and the per-lesson
 * reference lists. Each lives in its own chunk, built by the
 * `quanta:curriculum-split` Vite plugin, so opening one lesson downloads one
 * course rather than all 28.
 *
 * Every loader caches its promise, because React's `use` hook re-reads the
 * same promise on each render and would otherwise suspend forever on a new
 * one. A failed load drops out of the cache so a later attempt can retry.
 */
import { lessonTrack, tracks } from "@/features/learning/model/catalog";
import type { CaseStudy, Lesson, Track } from "@/features/learning/model/types";
import { courseChunks } from "@/i8n/courses";
import { caseChunks, lessonChunks } from "virtual:curriculum-chunks";

export type CourseCases = {
  caseStudies: CaseStudy[];
  /** The case each lesson of this course works through, by lesson id. */
  caseIds: Record<string, string>;
};

type Reference = { title: string; url: string };

function cached<T>(
  store: Map<string, Promise<T>>,
  key: string,
  create: () => Promise<T>,
) {
  const existing = store.get(key);
  if (existing) return existing;
  const promise = create().catch((error: unknown) => {
    store.delete(key);
    throw error;
  });
  store.set(key, promise);
  return promise;
}

const caseStore = new Map<string, Promise<CourseCases>>();
const trackStore = new Map<string, Promise<Track>>();

function chunk<T>(
  chunks: Record<string, (() => Promise<{ default: T }>) | undefined>,
  trackId: string,
) {
  const load = chunks[trackId];
  if (!load) throw new Error(`Unknown course: ${trackId}`);
  return load().then((module) => module.default);
}

/** The case studies of one course, without its lesson texts. */
export function loadCases(trackId: string): Promise<CourseCases> {
  return cached(caseStore, trackId, () =>
    chunk(
      (courseChunks()?.cases as typeof caseChunks | undefined) ?? caseChunks,
      trackId,
    ),
  );
}

/** One whole course: its index entry with every body merged back in. */
export function loadTrack(trackId: string): Promise<Track> {
  return cached(trackStore, trackId, async () => {
    const meta = tracks.find((track) => track.id === trackId);
    if (!meta) throw new Error(`Unknown course: ${trackId}`);
    const [bodies, cases] = await Promise.all([
      chunk(
        (courseChunks()?.lessons as typeof lessonChunks | undefined) ??
          lessonChunks,
        trackId,
      ),
      loadCases(trackId),
    ]);
    return {
      ...meta,
      caseStudies: cases.caseStudies,
      modules: meta.modules.map(
        (lesson) => ({ ...lesson, ...bodies.lessons[lesson.id] }) as Lesson,
      ),
      exams: meta.exams.map((exam) => ({
        ...exam,
        questions: bodies.exams[exam.id],
      })),
    };
  });
}

/** The whole course a lesson belongs to, ready for the lesson reader. */
export function loadLessonTrack(lessonId: string): Promise<Track> {
  const track = lessonTrack(lessonId);
  if (!track) return Promise.reject(new Error(`Unknown lesson: ${lessonId}`));
  return loadTrack(track.id);
}

let searchText: Promise<Record<string, string>> | undefined;

/**
 * The text the curriculum page searches, course by course: course title,
 * description, reading guide, and every lesson's title, subtitle and content,
 * lowercased. It is built while bundling, so the page neither downloads nor
 * assembles it until someone searches.
 */
export function loadSearchText(): Promise<Record<string, string>> {
  // A translated locale searches its own text, so a reader can type in it.
  const translated = courseChunks()?.search;
  searchText ??= (
    translated ? translated() : import("virtual:curriculum-search")
  )
    .then((module) => module.default)
    .catch((error: unknown) => {
      searchText = undefined;
      throw error;
    });
  return searchText;
}

let lessonReferences: Promise<Record<string, Reference[]>> | undefined;

/** Every lesson's reference list, by lesson id. */
export function loadLessonReferences(): Promise<Record<string, Reference[]>> {
  lessonReferences ??= import("virtual:curriculum-references")
    .then((module) => module.default)
    .catch((error: unknown) => {
      lessonReferences = undefined;
      throw error;
    });
  return lessonReferences;
}
