// The data lab's API client (/api/v1/data). JSON calls go through the shared
// client; uploads have their own helper, because the shared one sends JSON with
// a 20 s timeout and an upload is a raw file body that may take longer.
import {
  CREATE_WAIT_SECONDS,
  type LabJob,
  isLabJob,
  jobError,
  waitForJob,
} from "@/features/labs/api/jobs";
import { api, ApiError, post } from "@/shared/api/client";
import type {
  PipelineSpec,
  StreamRunDetail,
  StreamRunSummary,
  StreamTemplates,
  Validation,
} from "@/features/data/model/streams";
import type {
  DriftView,
  QualityCatalog,
  QualityConfig,
  SavedQualityConfig,
} from "@/features/data/model/qualityConfig";
import type {
  ActionList,
  DatasetDetail,
  DatasetList,
  DeadLetters,
  Diff,
  ChangeKind,
  ExperimentChoice,
  FixtureName,
  IngestOptions,
  IngestionJob,
  LayerKind,
  LayerList,
  LayerQuery,
  ObservationList,
  ReconcileRequest,
  QualityList,
  QualityResult,
  RestoreResult,
  SectorList,
  SecurityList,
  Series,
  StartedRun,
  StoreSource,
  UniverseMembers,
  Usage,
  View,
} from "@/features/data/model/types";

const BASE = "/data";
/** The research API a store-backed run starts through (the data lab only posts to it). */
const RESEARCH = "/research";
/** Long enough for a capped synchronous ingestion (the server stops at its budget). */
export const UPLOAD_TIMEOUT_MS = 120_000;

type Query = Record<string, string | number | boolean | null | undefined>;

/** `?a=1&b=2`, skipping empty values, or "" when nothing is set. */
export function query(params: Query): string {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(name, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

const id = (value: string) => encodeURIComponent(value);

/** The query string an upload's settings travel in. */
export function ingestQuery(options: IngestOptions): string {
  const { columns, ...rest } = options;
  const mapped =
    columns && Object.keys(columns).length
      ? JSON.stringify(columns)
      : undefined;
  return query({
    ...rest,
    synthetic: rest.synthetic ? true : undefined,
    columns: mapped,
  });
}

/**
 * POST a file as the raw request body. The server reads it as a stream, so no
 * multipart encoding is needed; settings go in the query string.
 */
export async function uploadFile(
  file: Blob,
  options: IngestOptions,
  timeoutMs = UPLOAD_TIMEOUT_MS,
  onJob?: (job: LabJob) => void,
): Promise<IngestionJob> {
  let response: Response;
  const wait = `${ingestQuery(options) ? "&" : "?"}wait=${CREATE_WAIT_SECONDS}`;
  try {
    response = await fetch(
      `/api/v1${BASE}/ingest${ingestQuery(options)}${wait}`,
      {
        method: "POST",
        credentials: "same-origin",
        body: file,
        headers: { "Content-Type": "application/octet-stream" },
        signal: AbortSignal.timeout(timeoutMs),
      },
    );
  } catch {
    throw new ApiError(
      "The upload did not reach the API. Check the connection and that the backend is running.",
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
    throw new ApiError(
      typeof detail === "string" ? detail : "The upload could not be ingested.",
      response.status,
    );
  }
  return settled(body as IngestionJob | LabJob, onJob);
}

/**
 * An ingestion answers 202 with its lab job when it has not ended within `wait`
 * seconds: poll the job, then read the record, which says how it ended (completed,
 * paused or failed, with its checkpoint).
 */
async function settled(
  answer: IngestionJob | LabJob,
  onJob?: (job: LabJob) => void,
): Promise<IngestionJob> {
  if (!isLabJob(answer)) return answer;
  const job = await waitForJob(answer, onJob);
  if (job.refusal) throw jobError(job);
  return api<IngestionJob>(`${BASE}/jobs/${id(job.subject_id)}`);
}

export const dataApi = {
  list: () => api<DatasetList>(`${BASE}/datasets`),
  get: (datasetId: string) =>
    api<DatasetDetail>(`${BASE}/datasets/${id(datasetId)}`),
  loadFixture: (seed?: number, fixture?: FixtureName) =>
    post<DatasetDetail>(`${BASE}/datasets/fixtures`, {
      ...(seed === undefined ? {} : { seed }),
      ...(fixture ? { fixture } : {}),
    }),
  securities: (datasetId: string, asOf?: string, ticker?: string) =>
    api<SecurityList>(
      `${BASE}/datasets/${id(datasetId)}/securities${query({ as_of: asOf, ticker })}`,
    ),
  series: (
    datasetId: string,
    securityId: string,
    view: View = "raw",
    asOf?: string,
    version?: number,
  ) =>
    api<Series>(
      `${BASE}/datasets/${id(datasetId)}/securities/${id(securityId)}/series${query(
        {
          view,
          as_of: asOf,
          version,
        },
      )}`,
    ),
  actions: (
    datasetId: string,
    asOf?: string,
    securityId?: string,
    type?: string,
  ) =>
    api<ActionList>(
      `${BASE}/datasets/${id(datasetId)}/actions${query({
        as_of: asOf,
        security_id: securityId,
        type,
      })}`,
    ),
  universe: (datasetId: string, universe: string, asOf?: string) =>
    api<UniverseMembers>(
      `${BASE}/datasets/${id(datasetId)}/universes/${id(universe)}${query({ as_of: asOf })}`,
    ),
  layer: (datasetId: string, kind: LayerKind, params: LayerQuery = {}) =>
    api<LayerList>(
      `${BASE}/datasets/${id(datasetId)}/layers/${kind}${query(params)}`,
    ),
  observations: (
    datasetId: string,
    asOf?: string,
    securityId?: string,
    field?: string,
  ) =>
    api<ObservationList>(
      `${BASE}/datasets/${id(datasetId)}/observations${query({
        as_of: asOf,
        security_id: securityId,
        field,
      })}`,
    ),
  sectors: (
    datasetId: string,
    asOf?: string,
    securityId?: string,
    scheme?: string,
  ) =>
    api<SectorList>(
      `${BASE}/datasets/${id(datasetId)}/sectors${query({
        as_of: asOf,
        security_id: securityId,
        scheme,
      })}`,
    ),
  /** The owner's research experiments, to pick one for a store-backed run. */
  experiments: () =>
    api<{ experiments: ExperimentChoice[] }>(`${RESEARCH}/experiments`),
  /** Start a research run on one member of a store's universe as of an instant. */
  storeRun: (experimentId: string, store: StoreSource) =>
    post<StartedRun>(`${RESEARCH}/experiments/${id(experimentId)}/runs`, {
      store,
    }),
  quality: (datasetId: string) =>
    api<QualityList>(`${BASE}/datasets/${id(datasetId)}/quality`),
  /** Run the store's saved rules (an empty body) and store the result. */
  runQuality: (datasetId: string) =>
    post<QualityResult>(`${BASE}/datasets/${id(datasetId)}/quality`, {}),
  /** Reconcile a store's bars with another store's; kept as a quality result. */
  reconcile: (datasetId: string, body: ReconcileRequest) =>
    post<QualityResult>(`${BASE}/datasets/${id(datasetId)}/reconcile`, body),
  /** Every rule with its defaults and bounds, the calendar presets, the default. */
  qualityRules: () => api<QualityCatalog>(`${BASE}/quality/rules`),
  qualityConfig: (datasetId: string) =>
    api<SavedQualityConfig>(`${BASE}/datasets/${id(datasetId)}/quality/config`),
  /** Save a configuration as the store's next version (unchanged when equal). */
  saveQualityConfig: (datasetId: string, config: QualityConfig) =>
    api<SavedQualityConfig>(
      `${BASE}/datasets/${id(datasetId)}/quality/config`,
      { method: "PUT", body: JSON.stringify(config) },
    ),
  drift: (
    datasetId: string,
    options: {
      mode: "window" | "version";
      recentSessions?: number;
      referenceSessions?: number;
      base?: number;
      securityId?: string;
    },
  ) =>
    api<DriftView>(
      `${BASE}/datasets/${id(datasetId)}/quality/drift${query({
        mode: options.mode,
        recent_sessions: options.recentSessions,
        reference_sessions: options.referenceSessions,
        base: options.base,
        security_id: options.securityId,
      })}`,
    ),
  diff: (
    datasetId: string,
    base: number,
    target: number,
    page: {
      offset?: number;
      limit?: number;
      change?: ChangeKind | null;
      securityId?: string;
      against?: string;
    } = {},
  ) =>
    api<Diff>(
      `${BASE}/datasets/${id(datasetId)}/diff${query({
        base,
        target,
        offset: page.offset,
        limit: page.limit,
        change: page.change,
        security_id: page.securityId,
        against: page.against,
      })}`,
    ),
  deleteDataset: (datasetId: string) =>
    api<null>(`${BASE}/datasets/${id(datasetId)}`, { method: "DELETE" }),
  deleteVersion: (datasetId: string, number: number) =>
    api<null>(`${BASE}/datasets/${id(datasetId)}/versions/${number}`, {
      method: "DELETE",
    }),
  /** Register version `number`'s content as a new version, with an audit record. */
  restoreVersion: (datasetId: string, number: number, reason?: string) =>
    post<RestoreResult>(
      `${BASE}/datasets/${id(datasetId)}/versions/${number}/restore`,
      reason ? { reason } : {},
    ),
  usage: () => api<Usage>(`${BASE}/usage`),
  jobs: () => api<{ jobs: IngestionJob[] }>(`${BASE}/jobs`),
  job: (jobId: string) => api<IngestionJob>(`${BASE}/jobs/${id(jobId)}`),
  resume: async (jobId: string, onJob?: (job: LabJob) => void) =>
    settled(
      await api<IngestionJob | LabJob>(
        `${BASE}/jobs/${id(jobId)}/resume?wait=${CREATE_WAIT_SECONDS}`,
        { method: "POST", signal: AbortSignal.timeout(UPLOAD_TIMEOUT_MS) },
      ),
      onJob,
    ),
  deleteJob: (jobId: string) =>
    api<null>(`${BASE}/jobs/${id(jobId)}`, { method: "DELETE" }),
  deadLetters: (jobId: string, offset = 0, limit = 100) =>
    api<DeadLetters>(
      `${BASE}/jobs/${id(jobId)}/dead-letters${query({ offset, limit })}`,
    ),
  upload: uploadFile,
};

const STREAMS = `${BASE}/streams`;

/** A create's answer: the resource (201), or its lab job (202) to wait for first. */
async function resource<T>(
  answer: T | LabJob,
  read: (subjectId: string) => Promise<T>,
  onJob?: (job: LabJob) => void,
): Promise<T> {
  if (!isLabJob(answer)) return answer;
  const job = await waitForJob(answer, onJob);
  if (job.state !== "completed") throw jobError(job);
  return read(job.subject_id);
}

/** Stream pipelines (PRD §8.2E): templates, validation and the owner's runs. */
export const streamsApi = {
  templates: () => api<StreamTemplates>(`${STREAMS}/templates`),
  validate: (spec: PipelineSpec) =>
    post<Validation>(`${STREAMS}/validate`, spec),
  runs: () =>
    api<{ runs: StreamRunSummary[]; limits: { runs: number } }>(
      `${STREAMS}/runs`,
    ),
  run: (runId: string) => api<StreamRunDetail>(`${STREAMS}/runs/${id(runId)}`),
  start: async (
    body: { spec: PipelineSpec; max_events: number; title?: string },
    onJob?: (job: LabJob) => void,
  ) =>
    resource(
      await post<StreamRunSummary | LabJob>(
        `${STREAMS}/runs?wait=${CREATE_WAIT_SECONDS}`,
        body,
      ),
      (runId) => api<StreamRunSummary>(`${STREAMS}/runs/${id(runId)}`),
      onJob,
    ),
  /** Queue the simulation a simulator sink made ready; resolves to its id. */
  simulate: async (
    runId: string,
    sink: string,
    onJob?: (job: LabJob) => void,
  ) =>
    resource(
      await post<{ id: string } | LabJob>(
        `${STREAMS}/runs/${id(runId)}/simulations${query({ sink, wait: CREATE_WAIT_SECONDS })}`,
        {},
      ),
      async (simulationId) => ({ id: simulationId }),
      onJob,
    ),
  remove: (runId: string) =>
    api<null>(`${STREAMS}/runs/${id(runId)}`, { method: "DELETE" }),
};
