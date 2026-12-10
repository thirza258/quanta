// The labs' practical exercises (/api/v1/labs/exercises; docs/LABS_OPERATIONS.md,
// "Practical exercises"). Read-only content: no sign-in, no owner.
import { query } from "@/features/data/api/client";
import type {
  Exercise,
  ExerciseListing,
  ExerciseMode,
  LabId,
} from "@/features/labs/model/types";
import { api } from "@/shared/api/client";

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
};
