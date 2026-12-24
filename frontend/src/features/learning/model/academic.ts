/**
 * Academic specialization tracks and career paths (content/authoring/academic_tracks.py,
 * generated into content/catalog/academic-tracks.json by the catalogue build).
 *
 * A path's courses are already in competency order: every course comes after its
 * prerequisites. What a page adds is where the learner stands on it, from the same
 * course progress the curriculum shows.
 */
import data from "@content/catalog/academic-tracks.json";
import type { TrackMeta } from "@/features/learning/model/types";

export type AcademicTrack = {
  id: string;
  number: number;
  title: string;
  summary: string;
  courses: string[];
  electives: string[];
};

export type CareerPath = {
  id: string;
  title: string;
  audience: string;
  summary: string;
  goals: string[];
  courses: string[];
};

export const academicTracks = data.tracks as AcademicTrack[];
export const careerPaths = data.paths as CareerPath[];

export type CourseStanding = "complete" | "available" | "locked";

/** Whether a course is finished, open (its prerequisites are finished) or locked. */
export function standing(
  course: TrackMeta,
  done: (courseId: string) => boolean,
): CourseStanding {
  if (done(course.id)) return "complete";
  const hard = course.prerequisite_course_ids ?? [];
  const anyOf = course.prerequisite_any_of ?? [];
  const ready = hard.every(done) && (anyOf.length === 0 || anyOf.some(done));
  return ready ? "available" : "locked";
}

export type PathStep = {
  course: TrackMeta;
  standing: CourseStanding;
  goal: boolean;
};

/** Each course of a path with its standing, the next open course, and the share done. */
export function pathProgress(
  path: CareerPath,
  byId: Map<string, TrackMeta>,
  done: (courseId: string) => boolean,
) {
  const steps: PathStep[] = path.courses
    .map((id) => byId.get(id))
    .filter((course): course is TrackMeta => Boolean(course))
    .map((course) => ({
      course,
      standing: standing(course, done),
      goal: path.goals.includes(course.id),
    }));
  const complete = steps.filter((step) => step.standing === "complete").length;
  const next = steps.find((step) => step.standing === "available") ?? null;
  return {
    steps,
    complete,
    total: steps.length,
    percent: steps.length ? Math.round((complete / steps.length) * 100) : 0,
    next,
  };
}
