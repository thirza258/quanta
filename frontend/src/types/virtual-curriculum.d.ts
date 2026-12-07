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
