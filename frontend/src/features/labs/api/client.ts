// The labs' practical exercises (/api/v1/labs/exercises; docs/LABS_OPERATIONS.md,
// "Practical exercises"). The content needs no owner; grading a challenge reads the
// caller's own linked results.
import { query } from "@/features/data/api/client";
import type {
  Evaluation,
  EvaluationLink,
  Exercise,
  ExerciseListing,
  ExerciseMode,
  LabId,
} from "@/features/labs/model/types";
import { api, post } from "@/shared/api/client";

const BASE = "/labs/exercises";

export type ListOptions = {
  lab?: LabId | null;
  mode?: ExerciseMode | null;
  /** Every field of each exercise, not a summary. */
  full?: boolean;
};

export const exercisesApi = {
  list: ({ lab, mode, full }: ListOptions = {}) =>
    api<ExerciseListing>(
      `${BASE}${query({ lab, mode, full: full ? true : undefined })}`,
    ),
  get: (exerciseId: string) =>
    api<Exercise>(`${BASE}/${encodeURIComponent(exerciseId)}`),
  schema: () => api<Record<string, unknown>>(`${BASE}/schema`),
  /** Grade a challenge against the caller's linked results; the evaluation is kept. */
  evaluate: (exerciseId: string, links: EvaluationLink[]) =>
    post<Evaluation>(`${BASE}/${encodeURIComponent(exerciseId)}/evaluate`, {
      links,
    }),
  evaluations: (exerciseId: string) =>
    api<{ exercise_id: string; evaluations: Evaluation[] }>(
      `${BASE}/${encodeURIComponent(exerciseId)}/evaluations`,
    ),
};
