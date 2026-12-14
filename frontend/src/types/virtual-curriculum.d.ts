/**
 * Types for the curriculum chunks that the `quanta:curriculum-split` Vite
 * plugin (see `vite-plugins/curriculum.ts`) builds out of
 * `content/catalog/curriculum.json`. The plugin derives them from that one
 * file, so these declarations describe what it emits, not a second source.
 */
declare module "virtual:curriculum-index" {
  import type { TrackMeta } from "@/features/learning/model/types";
  const tracks: TrackMeta[];
  export default tracks;
}

declare module "virtual:curriculum-chunks" {
  import type { LessonBody } from "@/features/learning/model/types";
  import type { ExamQuestion } from "@/features/assessments/model/types";
  import type { CourseCases } from "@/features/learning/model/catalog-body";

  export type CourseBodies = {
    /** Lesson bodies by lesson id. */
    lessons: Record<string, LessonBody>;
    /** Exam questions by exam id. */
    exams: Record<string, ExamQuestion[]>;
  };

  export const lessonChunks: Record<
    string,
    () => Promise<{ default: CourseBodies }>
  >;
  export const caseChunks: Record<
    string,
    () => Promise<{ default: CourseCases }>
  >;
}

declare module "virtual:curriculum-search" {
  /** Lowercased searchable text by course id. */
  const search: Record<string, string>;
  export default search;
}

declare module "virtual:curriculum-references" {
  /** Reference lists by lesson id. */
  const references: Record<string, { title: string; url: string }[]>;
  export default references;
}

declare module "virtual:curriculum-locales" {
  type Loader<T> = () => Promise<{ default: T }>;
  /**
   * Per translated locale, the same modules as the English catalog, built
   * from `src/i8n/locales/<locale>/courses.json`. Only locales whose
   * translated catalog existed at build time are listed.
   */
  export const locales: Record<
    string,
    {
      index: Loader<unknown[]>;
      search: Loader<Record<string, string>>;
      lessons: Record<string, Loader<unknown>>;
      cases: Record<string, Loader<unknown>>;
    }
  >;
}
