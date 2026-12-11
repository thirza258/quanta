import { api, ApiError } from "@/shared/api/client";

/**
 * The Artifact Explorer (labs PRD §6.3): the owner's output artifacts, each
 * with its SHA-256, size, producer and provenance, downloadable where its
 * bytes are kept. The API digests the bytes again on every download and
 * refuses any that no longer match. Filtered by run, the list is the run's
 * lineage: what the run produced, and the notes, validation reports and risk
 * reports whose provenance names it.
 */

export const ARTIFACT_KINDS = [
  "run_results",
  "research_note",
  "validation_report",
  "risk_report",
  "market_simulation",
  "model_deletion",
  "simulated_execution",
  "model_approval",
  "stream_run",
] as const;

export type ArtifactKind = (typeof ARTIFACT_KINDS)[number];

/** The API's labels, for a kind the owner has no artifact of yet. */
export const ARTIFACT_KIND_LABELS: Record<ArtifactKind, string> = {
  run_results: "Run results",
  research_note: "Research note",
  validation_report: "Validation report",
  risk_report: "Risk report",
  market_simulation: "Market simulation",
  model_deletion: "Model deletion record",
  simulated_execution: "Simulated execution",
  model_approval: "Model approval record",
  stream_run: "Stream pipeline run",
};

export type ArtifactSummary = {
  id: string;
  kind: ArtifactKind;
  label: string;
  sha256: string;
  size: number;
  media_type: string;
  producer_kind: string;
  producer_id: string;
  run_id: string | null;
  experiment_id: string | null;
  downloadable: boolean;
  created_at: string;
};

export type RunFacet = {
  run_id: string;
  run_number: number;
  experiment_id: string;
  experiment_number: number;
  experiment_title: string;
};

export type ArtifactList = {
  artifacts: ArtifactSummary[];
  total: number;
  limit: number;
  kinds: { kind: ArtifactKind; label: string; count: number }[];
  runs: RunFacet[];
};

export type ArtifactDetail = ArtifactSummary & {
  storage_ref: string | null;
  provenance: Record<string, unknown>;
  links: {
    experiment: { id: string; number: number; title: string } | null;
    run: { id: string; number: number; kind: string } | null;
    model: { id: string; version: number | null } | null;
    risk_report: {
      id: string;
      portfolio_id: string;
      created_at: string;
    } | null;
  };
};

export type ArtifactFilters = { kind?: ArtifactKind; run?: string };

const base = "/research/artifacts";
const isKind = (value: string | null): value is ArtifactKind =>
  (ARTIFACT_KINDS as readonly string[]).includes(value ?? "");

export const artifactApi = {
  list(filters: ArtifactFilters) {
    const query = new URLSearchParams();
    if (filters.kind) query.set("kind", filters.kind);
    if (filters.run) query.set("run_id", filters.run);
    const search = query.toString();
    return api<ArtifactList>(search ? `${base}?${search}` : base);
  },
  get: (id: string) => api<ArtifactDetail>(`${base}/${encodeURIComponent(id)}`),
  downloadUrl: (id: string) =>
    `/api/v1${base}/${encodeURIComponent(id)}/download`,
  /** Fetch the verified bytes and save them under the server's file name. */
  async download(id: string) {
    let response: Response;
    try {
      response = await fetch(artifactApi.downloadUrl(id), {
        credentials: "same-origin",
        signal: AbortSignal.timeout(30000),
      });
    } catch {
      throw new ApiError("The API is unavailable.", 0);
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new ApiError(
        typeof body?.detail === "string"
          ? body.detail
          : "The artifact could not be downloaded.",
        response.status,
      );
    }
    const name =
      /filename="([^"]+)"/.exec(
        response.headers.get("Content-Disposition") || "",
      )?.[1] || `quanta-artifact-${id}`;
    const url = URL.createObjectURL(await response.blob());
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = name;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};

/** The filters held in the address bar (`?kind=…&run=…`). */
export function filtersFromParams(params: URLSearchParams): ArtifactFilters {
  const filters: ArtifactFilters = {};
  const kind = params.get("kind");
  if (isKind(kind)) filters.kind = kind;
  const run = params.get("run");
  if (run) filters.run = run;
  return filters;
}

/** `current` with the filters replaced; other parameters are kept. */
export function filtersToParams(
  filters: ArtifactFilters,
  current: URLSearchParams = new URLSearchParams(),
): URLSearchParams {
  const next = new URLSearchParams(current);
  next.delete("kind");
  next.delete("run");
  if (filters.kind) next.set("kind", filters.kind);
  if (filters.run) next.set("run", filters.run);
  return next;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(1)} ${units[unit]}`;
}

/** Nested provenance as dotted keys and display values, in document order. */
export function provenanceRows(
  value: Record<string, unknown>,
  prefix = "",
): { key: string; value: string }[] {
  return Object.entries(value).flatMap(([key, item]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    if (item && typeof item === "object" && !Array.isArray(item))
      return provenanceRows(item as Record<string, unknown>, path);
    return [
      {
        key: path,
        value:
          item == null
            ? "—"
            : typeof item === "object"
              ? JSON.stringify(item)
              : String(item),
      },
    ];
  });
}

/** Where an artifact's bytes are, in words. */
export function storageLabel(
  artifact: Pick<ArtifactDetail, "downloadable" | "storage_ref">,
): string {
  const ref = artifact.storage_ref ?? "";
  if (!artifact.downloadable) return "Not kept: the SHA-256 is a receipt";
  if (ref.startsWith("researchrun:")) return "Kept inline on its run";
  if (ref.startsWith("modelversion:"))
    return "Kept inline on its model version";
  if (ref.startsWith("riskreport:")) return "Kept inline on its risk report";
  return "Kept as a content-addressed file";
}

export const runFacetLabel = (facet: RunFacet) =>
  `Experiment #${facet.experiment_number} · ${facet.experiment_title} · run #${facet.run_number}`;

/**
 * A run's output artifacts (labs M18A), each linked to its page in the
 * Artifact Explorer, filtered by the run so the rest of its lineage is a click
 * away.
 */
export function runArtifactLinks(
  runId: string,
  artifacts: ArtifactSummary[] | undefined,
): {
  all: string;
  items: {
    id: string;
    kind: string;
    label: string;
    sha256: string;
    href: string;
  }[];
} {
  const query = (artifact?: string) => {
    const params = new URLSearchParams({ run: runId });
    if (artifact) params.set("artifact", artifact);
    return `${base}?${params}`;
  };
  return {
    all: query(),
    items: (artifacts ?? []).map((artifact) => ({
      id: artifact.id,
      kind: ARTIFACT_KIND_LABELS[artifact.kind] ?? artifact.kind,
      label: artifact.label,
      sha256: artifact.sha256,
      href: query(artifact.id),
    })),
  };
}
