// The practical exercises of the four labs (PRD §16), as the API serves them
// (/api/v1/labs/exercises). The schema is the Pydantic model in
// backend/quanta/services/lab_exercises.py; content/labs/exercises.schema.json
// is generated from it.

export type LabId =
  "market-simulator" | "research-workbench" | "risk-lab" | "data-lab";

export type ExerciseMode = "guided" | "research" | "challenge";

export type LabInfo = {
  id: LabId;
  title: string;
  prd_section: string;
  purpose: string;
  related_courses: string[];
};

/** What the list returns for each exercise unless `full=true`. */
export type ExerciseSummary = {
  id: string;
  lab: LabId;
  prd_item: number;
  mode: ExerciseMode;
  title: string;
  estimated_minutes: number;
  prerequisites: string[];
  /** A backend test runs the exercise end to end. */
  verified: boolean;
};

export type ExerciseListing = {
  version: number;
  note: string;
  synthetic: true;
  modes: Record<ExerciseMode, string>;
  labs: LabInfo[];
  exercises: ExerciseSummary[];
};

export type JsonObject = Record<string, unknown>;

/** A labelled synthetic input and the request that loads or generates it. */
export type DatasetRequirement = {
  name: string;
  synthetic: true;
  endpoint: string;
  body?: JsonObject | null;
  /** A small synthetic file given in full, uploaded as the request body. */
  content?: string | null;
  note?: string;
};

/** One instruction: it calls an endpoint, opens a page, or neither. */
export type ExerciseStep = {
  text: string;
  endpoint?: string | null;
  page?: string | null;
  body?: JsonObject | null;
  query?: JsonObject | null;
};

export type Criterion = { id: string; text: string };

/** A section of the repository's docs: `cite` appears verbatim in `doc`. */
export type Reference = { doc: string; cite: string; note?: string };

export type Exercise = {
  id: string;
  lab: LabId;
  prd_item: number;
  mode: ExerciseMode;
  title: string;
  estimated_minutes: number;
  learning_objectives: string[];
  prerequisites: string[];
  datasets: DatasetRequirement[];
  steps: ExerciseStep[];
  expected_outputs: string[];
  evaluation_criteria: Criterion[];
  failure_modes: string[];
  references: Reference[];
  /** Research mode: what the learner varies. */
  variables?: string[];
  /** Challenge mode: what the answer must meet. */
  constraints?: string[];
  /** The backend test that runs this exercise, as `path::function`. */
  verified_by?: string | null;
  synthetic?: true;
};
