// Lab jobs (/api/v1/labs/jobs; backend services/labjobs.py, labs build-queue item 9).
//
// A market simulation, a risk report and an ingestion run as queued jobs. A create
// waits up to `wait` seconds for its job and then answers with the finished resource,
// as before, or with the job (202) when it has not ended. The page then polls the
// job, shows its progress and can cancel it.
import { ApiError, api } from "@/shared/api/client";

export type LabJobKind =
  "simulation" | "risk_report" | "ingestion" | "stream" | "research_run";

export type LabJobState =
  "queued" | "running" | "cancelling" | "completed" | "failed" | "cancelled";

export type LabJob = {
  id: string;
  kind: LabJobKind;
  subject_id: string;
  state: LabJobState;
  attempts: number;
  max_attempts: number;
  deadline_seconds: number;
  deadline_at: string | null;
  progress: {
    done?: number | null;
    total?: number | null;
    unit?: string | null;
    fraction?: number;
    stage?: string;
  };
  error: string | null;
  /** The status and detail the synchronous path would have answered with. */
  refusal: { status: number; detail: unknown } | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

/**
 * Seconds a create waits for its job before answering 202. Short, so a long job
 * shows its progress and a Cancel button at once; a quick one still answers with
 * the finished resource.
 */
export const CREATE_WAIT_SECONDS = 2;

export const POLL_MS = 1000;

const ENDED: LabJobState[] = ["completed", "failed", "cancelled"];

export function ended(job: LabJob): boolean {
  return ENDED.includes(job.state);
}

/** A create's answer is a job (202) when it has a subject and a deadline. */
export function isLabJob(value: unknown): value is LabJob {
  if (!value || typeof value !== "object") return false;
  const job = value as Partial<LabJob>;
  return (
    typeof job.id === "string" &&
    typeof job.subject_id === "string" &&
    typeof job.state === "string" &&
    typeof job.deadline_seconds === "number"
  );
}

const id = (value: string) => encodeURIComponent(value);

export const labJobsApi = {
  get: (jobId: string) => api<LabJob>(`/labs/jobs/${id(jobId)}`),
  /** A queued job is cancelled at once; a running one at its next safe point. */
  cancel: (jobId: string) =>
    api<LabJob>(`/labs/jobs/${id(jobId)}/cancel`, { method: "POST" }),
};

const pause = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Poll a job until it ends, reporting each state to `onUpdate`. */
export async function waitForJob(
  job: LabJob,
  onUpdate?: (job: LabJob) => void,
  pollMs = POLL_MS,
): Promise<LabJob> {
  let current = job;
  onUpdate?.(current);
  while (!ended(current)) {
    await pause(pollMs);
    current = await labJobsApi.get(current.id);
    onUpdate?.(current);
  }
  return current;
}

/** The error a job that did not complete stands for, as the create would have thrown. */
export function jobError(job: LabJob): ApiError {
  const detail = job.refusal?.detail;
  if (typeof detail === "string")
    return new ApiError(detail, job.refusal!.status);
  if (job.state === "cancelled")
    return new ApiError(job.error || "Cancelled by its owner.", 409);
  return new ApiError(
    job.error || "The job failed.",
    job.refusal?.status ?? 500,
  );
}

/** One line for a job in progress: its state, and how far it got. */
export function progressText(job: LabJob): string {
  const state =
    job.state === "cancelling"
      ? "Cancelling"
      : job.state[0].toUpperCase() + job.state.slice(1);
  const { done, total, unit, fraction, stage } = job.progress ?? {};
  if (typeof fraction === "number")
    return `${state} · ${Math.round(fraction * 100)}%`;
  if (typeof done === "number")
    return `${state} · ${done}${total ? ` of ${total}` : ""}${unit ? ` ${unit}` : ""}`;
  if (stage) return `${state} · ${stage}`;
  return state;
}
