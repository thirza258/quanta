/**
 * The lookups every catalogue needs, written once so the eager index
 * (`catalog.ts`) and the whole-file catalogue used by the tests
 * (`catalog-full.ts`) cannot drift apart. The generic keeps the element types
 * of whichever course list it is given.
 */
type CatalogShape = {
  id: string;
  modules: { id: string }[];
  exams: { id: string }[];
};

export function createCatalog<T extends CatalogShape>(tracks: T[]) {
  // Reading a property off a generic gives the constraint's type, so the
  // element types are restated here to keep the caller's lesson and exam
  // types rather than the bare `{ id: string }` the constraint promises.
  type TrackLesson = T["modules"][number];
  type TrackExam = T["exams"][number];
  const lessons = tracks.flatMap((track) => track.modules) as TrackLesson[];
  const exams = tracks.flatMap((track) => track.exams) as TrackExam[];
  return {
    tracks,
    lessons,
    exams,
    findLesson: (id: string) => lessons.find((lesson) => lesson.id === id),
    lessonTrack: (id: string) =>
      tracks.find((track) => track.modules.some((lesson) => lesson.id === id)),
    findExam: (id: string) => exams.find((exam) => exam.id === id),
    examTrack: (id: string) =>
      tracks.find((track) => track.exams.some((exam) => exam.id === id)),
    trackLabel: (track: { id: string }) =>
      track.id === "trading-fundamentals"
        ? "START HERE"
        : `TRACK ${String(
            tracks.findIndex((item) => item.id === track.id),
          ).padStart(2, "0")}`,
  };
}
