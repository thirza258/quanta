import "@/features/research/experiment-detail.css";
import "@/features/research/reproducibility.css";
import { HashValue } from "@/features/research/components/experiment/ui";
import {
  ARTIFACT_KIND_LABELS,
  ARTIFACT_KINDS,
  artifactApi,
  filtersFromParams,
  filtersToParams,
  formatBytes,
  provenanceRows,
  runFacetLabel,
  storageLabel,
  type ArtifactDetail,
  type ArtifactKind,
  type ArtifactList,
  type ArtifactSummary,
} from "@/features/research/model/artifacts";
import { formatTimestamp } from "@/features/research/model/experiment";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import {
  Archive,
  CloudOff,
  Download,
  FileCheck2,
  LoaderCircle,
  RotateCcw,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

const errorOf = (error: unknown) =>
  error instanceof ApiError
    ? error
    : new ApiError((error as Error)?.message || "Unexpected error.", 0);

function DownloadButton({
  artifact,
  onError,
}: {
  artifact: Pick<ArtifactSummary, "id" | "label" | "downloadable">;
  onError: (message: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      className="button secondary small"
      disabled={!artifact.downloadable || busy}
      title={
        artifact.downloadable
          ? "Download, verified against its SHA-256"
          : "Its bytes are not kept: the SHA-256 is a receipt"
      }
      aria-label={`Download ${artifact.label}`}
      onClick={async () => {
        setBusy(true);
        onError("");
        try {
          await artifactApi.download(artifact.id);
        } catch (e) {
          onError(errorOf(e).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      {busy ? (
        <LoaderCircle size={14} className="spin" aria-hidden="true" />
      ) : (
        <Download size={14} aria-hidden="true" />
      )}
      Download
    </button>
  );
}

function ArtifactPanel({
  id,
  onError,
}: {
  id: string;
  onError: (message: string) => void;
}) {
  const [detail, setDetail] = useState<ArtifactDetail | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    setDetail(null);
    setError("");
    artifactApi
      .get(id)
      .then((next) => !cancelled && setDetail(next))
      .catch((e) => !cancelled && setError(errorOf(e).message));
    return () => {
      cancelled = true;
    };
  }, [id]);

  return (
    <section
      className="xd-card rx-detail"
      aria-labelledby="rx-artifact-title"
      aria-live="polite"
    >
      <div className="xd-card-head">
        <h2 id="rx-artifact-title">
          {detail ? detail.label : "Artifact"} details
        </h2>
        {detail ? <DownloadButton artifact={detail} onError={onError} /> : null}
      </div>
      {error ? (
        <p className="xd-hint is-error" role="alert">
          {error}
        </p>
      ) : !detail ? (
        <Loading label="Opening the artifact…" />
      ) : (
        <>
          <dl className="xd-pairs rx-pairs">
            <div>
              <dt>SHA-256</dt>
              <dd>
                <code className="rx-sha">{detail.sha256}</code>
              </dd>
            </div>
            <div>
              <dt>Size</dt>
              <dd>
                {formatBytes(detail.size)} · {detail.media_type}
              </dd>
            </div>
            <div>
              <dt>Stored</dt>
              <dd>{storageLabel(detail)}</dd>
            </div>
            <div>
              <dt>Created</dt>
              <dd>{formatTimestamp(detail.created_at)}</dd>
            </div>
            <div>
              <dt>Produced by</dt>
              <dd className="rx-links">
                {detail.links.experiment ? (
                  <Link
                    className="text-link"
                    to={`/research/${encodeURIComponent(detail.links.experiment.id)}`}
                  >
                    Experiment #{detail.links.experiment.number}{" "}
                    {detail.links.experiment.title}
                  </Link>
                ) : null}
                {detail.links.run ? (
                  <Link
                    className="text-link"
                    to={`/research/runs/${encodeURIComponent(detail.links.run.id)}/report`}
                  >
                    <FileCheck2 size={13} aria-hidden="true" />
                    Run #{detail.links.run.number} reproducibility report
                  </Link>
                ) : null}
                {detail.links.model ? (
                  <Link
                    className="text-link"
                    to={`/models/${encodeURIComponent(detail.links.model.id)}`}
                  >
                    Model
                    {detail.links.model.version != null
                      ? ` version ${detail.links.model.version}`
                      : ""}
                  </Link>
                ) : null}
                {detail.links.risk_report ? (
                  <Link
                    className="text-link"
                    to={`/risk/reports?${new URLSearchParams({
                      portfolio: detail.links.risk_report.portfolio_id,
                      report: detail.links.risk_report.id,
                    })}`}
                  >
                    Risk report {detail.links.risk_report.id.slice(0, 8)}
                  </Link>
                ) : null}
                {!detail.links.experiment &&
                !detail.links.run &&
                !detail.links.model &&
                !detail.links.risk_report ? (
                  <span className="muted">
                    {detail.producer_kind.replace(/_/g, " ")}
                  </span>
                ) : null}
              </dd>
            </div>
          </dl>
          <h3 className="xd-subhead">Provenance</h3>
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">Artifact provenance</caption>
              <thead>
                <tr>
                  <th scope="col">Field</th>
                  <th scope="col">Value</th>
                </tr>
              </thead>
              <tbody>
                {provenanceRows(detail.provenance).map((row) => (
                  <tr key={row.key}>
                    <th scope="row">
                      <code>{row.key}</code>
                    </th>
                    <td className="xd-wrap rx-value">{row.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

/** PRD §6.3 "Artifact Explorer": every output artifact of the owner. */
export default function ArtifactExplorer() {
  const [params, setParams] = useSearchParams();
  const filters = useMemo(() => filtersFromParams(params), [params]);
  const selected = params.get("artifact");
  const [list, setList] = useState<ArtifactList | null>(null);
  const [error, setError] = useState("");
  const [downloadError, setDownloadError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setError("");
    artifactApi
      .list(filters)
      .then((next) => {
        if (!cancelled) setList(next);
      })
      .catch((e) => {
        if (!cancelled) setError(errorOf(e).message);
      });
    return () => {
      cancelled = true;
    };
  }, [filters, attempt]);

  const update = (next: { kind?: ArtifactKind; run?: string }) => {
    const search = filtersToParams(next, params);
    search.delete("artifact");
    setParams(search);
  };
  const select = (id: string) => {
    const search = new URLSearchParams(params);
    search.set("artifact", id);
    setParams(search);
  };
  const runs = list?.runs ?? [];
  const runOf = (id: string | null) => runs.find((r) => r.run_id === id);
  const kindLabel = (kind: ArtifactKind) =>
    list?.kinds.find((k) => k.kind === kind)?.label ??
    ARTIFACT_KIND_LABELS[kind];

  return (
    <div className="page xd rx-page">
      <header className="xd-header">
        <div className="page-eyebrow">RESEARCH REGISTRY</div>
        <div className="xd-title-row">
          <div className="xd-title-block">
            <h1>Artifact Explorer</h1>
            <p className="page-subtitle">
              Every output your research produced: run results, research notes,
              validation reports, risk reports and market simulations, each with
              its SHA-256 and where it came from. Filtered by run, the list is
              the run's lineage, risk reports linked to it included. A download
              is checked against its SHA-256 before it is served.
            </p>
          </div>
        </div>
      </header>

      <section className="xd-card" aria-labelledby="rx-list-title">
        <div className="xd-card-head">
          <h2 id="rx-list-title">Artifacts</h2>
          {list ? (
            <p className="xd-hint" role="status">
              {list.total === list.artifacts.length
                ? `${list.total} ${list.total === 1 ? "artifact" : "artifacts"}`
                : `Newest ${list.artifacts.length} of ${list.total}`}
            </p>
          ) : null}
        </div>
        <div className="rx-filters" role="group" aria-label="Filters">
          <label>
            <span>Kind</span>
            <select
              value={filters.kind ?? ""}
              onChange={(event) =>
                update({
                  ...filters,
                  kind: (event.target.value || undefined) as
                    ArtifactKind | undefined,
                })
              }
            >
              <option value="">All kinds</option>
              {ARTIFACT_KINDS.map((kind) => {
                const count = list?.kinds.find((k) => k.kind === kind)?.count;
                return (
                  <option key={kind} value={kind}>
                    {kindLabel(kind)}
                    {count ? ` (${count})` : ""}
                  </option>
                );
              })}
            </select>
          </label>
          <label>
            <span>Run</span>
            <select
              value={filters.run ?? ""}
              onChange={(event) =>
                update({ ...filters, run: event.target.value || undefined })
              }
            >
              <option value="">All runs</option>
              {filters.run && !runOf(filters.run) ? (
                <option value={filters.run}>This run</option>
              ) : null}
              {runs.map((facet) => (
                <option key={facet.run_id} value={facet.run_id}>
                  {runFacetLabel(facet)}
                </option>
              ))}
            </select>
          </label>
          {filters.kind || filters.run ? (
            <button
              type="button"
              className="button secondary small"
              onClick={() => update({})}
            >
              Clear filters
            </button>
          ) : null}
        </div>
        {downloadError ? (
          <p className="xd-hint is-error" role="alert">
            {downloadError}
          </p>
        ) : null}
        {list === null ? (
          error ? (
            <div role="alert">
              <EmptyState
                icon={<CloudOff size={28} />}
                title="The artifacts could not be listed."
                description={error}
              >
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setAttempt((n) => n + 1)}
                >
                  <RotateCcw size={15} aria-hidden="true" />
                  Try again
                </button>
              </EmptyState>
            </div>
          ) : (
            <Loading label="Listing artifacts…" />
          )
        ) : list.artifacts.length ? (
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">Artifacts</caption>
              <thead>
                <tr>
                  <th scope="col">Kind</th>
                  <th scope="col">Produced by</th>
                  <th scope="col">SHA-256</th>
                  <th scope="col" className="num">
                    Size
                  </th>
                  <th scope="col">Created</th>
                  <th scope="col">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.artifacts.map((artifact) => {
                  const facet = runOf(artifact.run_id);
                  return (
                    <tr
                      key={artifact.id}
                      className={
                        artifact.id === selected ? "is-marked" : undefined
                      }
                    >
                      <th scope="row">
                        <button
                          type="button"
                          className="rx-row-link"
                          aria-current={
                            artifact.id === selected ? "true" : undefined
                          }
                          onClick={() => select(artifact.id)}
                        >
                          {artifact.label}
                        </button>
                      </th>
                      <td className="xd-wrap">
                        {facet
                          ? runFacetLabel(facet)
                          : artifact.producer_kind.replace(/_/g, " ")}
                      </td>
                      <td>
                        <HashValue value={artifact.sha256} label="SHA-256" />
                      </td>
                      <td className="num">{formatBytes(artifact.size)}</td>
                      <td>{formatTimestamp(artifact.created_at)}</td>
                      <td>
                        <DownloadButton
                          artifact={artifact}
                          onError={setDownloadError}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={<Archive size={28} />}
            title={
              filters.kind || filters.run
                ? "No artifact matches these filters."
                : "No artifact yet."
            }
            description="A completed run registers its results. Exporting a research note, registering a model version and storing a market simulation add theirs."
          >
            <Link className="button secondary" to="/research">
              Research registry
            </Link>
          </EmptyState>
        )}
      </section>

      {selected ? (
        <ArtifactPanel id={selected} onError={setDownloadError} />
      ) : null}
    </div>
  );
}
