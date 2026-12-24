// The market simulator's API client (/api/v1/simulator/markets;
// docs/MARKET_SIMULATOR.md, "HTTP API"). It has its own request helper because
// a refusal before a run is a 422 whose detail is an object, {code, reason,
// message}, which the shared client reduces to a generic sentence. The code is
// what tells a reader which limit was hit, so it is kept.
import {
  CREATE_WAIT_SECONDS,
  type LabJob,
  isLabJob,
  jobError,
  waitForJob,
} from "@/features/labs/api/jobs";
import { refusalText } from "@/features/marketsim/model/codes";
import type {
  AgentConfig,
  Analytics,
  Defaults,
  L3View,
  Page,
  Refusal,
  Replayed,
  SimConfig,
  Simulation,
  SimulationSummary,
  Snapshot,
  Trade,
} from "@/features/marketsim/model/types";
import { ApiError } from "@/shared/api/client";

const BASE = "/api/v1/simulator/markets";
/** A simulation runs in the request; the default one takes about a second. */
export const RUN_TIMEOUT_MS = 120_000;
/** The server's largest page. */
export const MAX_PAGE = 5000;

/** A simulation refused before it ran, with the limit's code. */
export class SimulationRefused extends ApiError {
  constructor(
    public refusal: Refusal,
    status: number,
  ) {
    super(refusalText(refusal), status);
  }
  get code() {
    return this.refusal.code;
  }
  get reason() {
    return this.refusal.reason;
  }
}

function isRefusal(value: unknown): value is Refusal {
  return (
    !!value &&
    typeof value === "object" &&
    typeof (value as Refusal).code === "number" &&
    typeof (value as Refusal).reason === "string"
  );
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 20_000,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      credentials: "same-origin",
      ...init,
      signal: AbortSignal.timeout(timeoutMs),
      headers: { "Content-Type": "application/json", ...init.headers },
    });
  } catch {
    throw new ApiError(
      "The API is unavailable. Start the app with npm run dev or Docker Compose.",
      0,
    );
  }
  const raw = await response.text();
  let body: unknown = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch {
    throw new ApiError(
      "The API answered with something other than JSON.",
      response.status,
    );
  }
  if (!response.ok) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    if (isRefusal(detail)) throw new SimulationRefused(detail, response.status);
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail
              .map(
                (e: { loc?: (string | number)[]; msg?: string }) =>
                  `${(e.loc ?? []).slice(1).join(".")}: ${e.msg ?? ""}`,
              )
              .join("; ")
          : "The request could not be completed.";
    throw new ApiError(message, response.status);
  }
  return body as T;
}

const id = (value: string) => encodeURIComponent(value);

async function all<Row>(path: string, pageSize: number): Promise<Row[]> {
  const rows: Row[] = [];
  for (let offset = 0; ; offset += pageSize) {
    const page = await request<Page<Row>>(
      `${path}?offset=${offset}&limit=${pageSize}`,
    );
    rows.push(...page.rows);
    if (!page.rows.length || rows.length >= page.total) return rows;
  }
}

export const marketApi = {
  defaults: () => request<Defaults>("/defaults"),
  list: () => request<SimulationSummary[]>(""),
  /**
   * Run a simulation. A long one answers 202 with its lab job: this polls it,
   * reporting each state to `onJob`, and resolves with the stored simulation's id.
   */
  create: async (
    config: SimConfig,
    onJob?: (job: LabJob) => void,
  ): Promise<{ id: string }> => {
    const answer = await request<SimulationSummary | LabJob>(
      `?wait=${CREATE_WAIT_SECONDS}`,
      { method: "POST", body: JSON.stringify(config) },
      RUN_TIMEOUT_MS,
    );
    if (!isLabJob(answer)) return answer;
    const job = await waitForJob(answer, onJob);
    if (job.state === "completed") return { id: job.subject_id };
    const detail = job.refusal?.detail;
    if (isRefusal(detail))
      throw new SimulationRefused(detail, job.refusal!.status);
    throw jobError(job);
  },
  get: (simulationId: string) => request<Simulation>(`/${id(simulationId)}`),
  /** Every trade, in order, a page at a time. */
  tapeAll: (simulationId: string, pageSize = MAX_PAGE) =>
    all<Trade>(`/${id(simulationId)}/tape`, pageSize),
  /** Every L2 snapshot; at most 5000, so one page. */
  snapshotsAll: (simulationId: string) =>
    all<Snapshot>(`/${id(simulationId)}/snapshots`, MAX_PAGE),
  analytics: (simulationId: string) =>
    request<Analytics>(`/${id(simulationId)}/analytics`),
  /** The resting orders of the top levels at a snapshot, rebuilt from the stored log. */
  l3: (simulationId: string, index: number, levels: number) =>
    request<L3View>(`/${id(simulationId)}/l3?index=${index}&levels=${levels}`),
  /** A `signal` agent replaying a Staging (or Production-ready) model version's
   * positions; it stores nothing. 404 for another owner's version, 409 for a
   * version not available for simulation. */
  signalAgent: (body: {
    model_version_id: string;
    quantity: number;
    bar_ms: number;
    start_ms: number;
    bars: number;
  }) =>
    request<{ agent: AgentConfig; schedule_end_ms: number; evidence: string }>(
      "/signal-agent",
      { method: "POST", body: JSON.stringify(body) },
      RUN_TIMEOUT_MS,
    ),
  /** Run the stored configuration and seed again and compare the digests. */
  replay: (simulationId: string) =>
    request<Replayed>(
      `/${id(simulationId)}/replay`,
      { method: "POST" },
      RUN_TIMEOUT_MS,
    ),
};
