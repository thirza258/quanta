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
  /** How many criteria a challenge grades against linked results. */
  graded?: number;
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

/** A criterion's automatic test against linked results (services/lab_grading.py). */
export type Check = {
  source: ResultSource;
  op: string;
  path: string;
  role?: string | null;
  value?: number | string | boolean | null;
  total?: string | null;
  other?: string | null;
  allowed?: string[];
  other_role?: string | null;
  fields?: string[];
  min_links?: number;
  tolerance?: number;
};

export type Criterion = { id: string; text: string; check?: Check | null };

/** The kinds of result a challenge can be graded against. */
export type ResultSource = "simulation" | "run" | "risk_report";

/** A result a challenge asks the learner to link, under a role. */
export type SubmissionSlot = {
  source: ResultSource;
  role?: string | null;
  text: string;
  min: number;
};

export type EvaluationLink = {
  source: ResultSource;
  id: string;
  role?: string | null;
};

export type CriterionStatus = "pass" | "fail" | "missing" | "self";

export type EvaluationCriterion = {
  id: string;
  text: string;
  status: CriterionStatus;
  detail: string;
  check?: Check;
};

export type Evaluation = {
  id: string;
  exercise_id: string;
  lab: LabId;
  catalogue_version: number;
  status: "passed" | "failed" | "incomplete";
  links: EvaluationLink[];
  criteria: EvaluationCriterion[];
  counts: Record<CriterionStatus, number>;
  synthetic: true;
  note: string;
  created_at: string;
};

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
  /** Challenge mode: the results to link for automatic grading. */
  submission?: SubmissionSlot[];
  synthetic?: true;
};
