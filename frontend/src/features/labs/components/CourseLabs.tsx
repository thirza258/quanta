import { exercisesApi } from "@/features/labs/api/client";
import {
  exerciseHref,
  exercisesForLesson,
  exercisesHref,
  LABS,
  labsForCourse,
  MODES,
} from "@/features/labs/model/exercises";
import type {
  ExerciseListing,
  ExerciseSummary,
} from "@/features/labs/model/types";
import { ArrowRight, FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import "./course-labs.css";

// One request per page load: the catalogue of exercises is read-only content.
let cached: Promise<ExerciseListing> | null = null;

function useListing(): ExerciseListing | null {
  const [listing, setListing] = useState<ExerciseListing | null>(null);
  useEffect(() => {
    let live = true;
    cached ??= exercisesApi.list();
    cached.then(
      (value) => live && setListing(value),
      () => {
        // Without the API the page simply has no lab links; try again next time.
        cached = null;
      },
    );
    return () => {
      live = false;
    };
  }, []);
  return listing;
}

function ExerciseItem({ exercise }: { exercise: ExerciseSummary }) {
  return (
    <li>
      <Link className="text-link" to={exerciseHref(exercise.id)}>
        {exercise.title}
      </Link>
      <span className="course-labs-meta">
        {LABS[exercise.lab].label} · {MODES[exercise.mode]} · about{" "}
        {exercise.estimated_minutes} min
      </span>
    </li>
  );
}

/** The lab exercises that build on one lesson (PRD §16), under the lesson. */
export function LessonLabExercises({ lessonId }: { lessonId: string }) {
  const listing = useListing();
  const exercises = listing ? exercisesForLesson(listing, lessonId) : [];
  if (!exercises.length) return null;
  return (
    <section
      className="lesson-objective course-labs"
      aria-label="Lab exercises for this lesson"
    >
      <span className="eyebrow">PRACTICE IN THE LABS</span>
      <p>
        {exercises.length === 1
          ? "This exercise builds"
          : "These exercises build"}{" "}
        on this lesson. They run on labelled synthetic data, not historical
        market data.
      </p>
      <ul>
        {exercises.map((exercise) => (
          <ExerciseItem key={exercise.id} exercise={exercise} />
        ))}
      </ul>
    </section>
  );
}

/** The labs a course attaches to, and the exercises built on its lessons. */
export function CourseLabExercises({
  courseId,
  lessonIds,
}: {
  courseId: string;
  lessonIds: string[];
}) {
  const listing = useListing();
  const labs = listing ? labsForCourse(listing, courseId, lessonIds) : [];
  if (!labs.length) return null;
  return (
    <section
      className="course-outcomes course-labs"
      aria-labelledby="course-labs-title"
    >
      <h2 id="course-labs-title">Practical lab exercises</h2>
      {labs.map(({ lab, exercises }) => (
        <div key={lab.id} className="course-labs-lab">
          <h3>
            <FlaskConical size={16} aria-hidden="true" />
            {LABS[lab.id].label}
          </h3>
          {exercises.length ? (
            <ul>
              {exercises.map((exercise) => (
                <ExerciseItem key={exercise.id} exercise={exercise} />
              ))}
            </ul>
          ) : (
            <p>This lab's exercises apply what the course teaches.</p>
          )}
          <Link className="text-link" to={exercisesHref(lab.id)}>
            All exercises for this lab <ArrowRight size={15} />
          </Link>
        </div>
      ))}
      <p>
        The exercises run on labelled synthetic data, not historical market
        data.
      </p>
    </section>
  );
}
