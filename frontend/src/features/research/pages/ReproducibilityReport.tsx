import "@/features/research/experiment-detail.css";
import "@/features/research/reproducibility.css";
import {
  HashValue,
  Notice,
  StatusBadge,
} from "@/features/research/components/experiment/ui";
import {
  artifactApi,
  formatBytes,
  type ArtifactSummary,
} from "@/features/research/model/artifacts";
import {
  formatTimestamp,
  hasProvenance,
  RUN_STATUS,
  type Tone,
} from "@/features/research/model/experiment";
import { RUN_KIND } from "@/features/research/model/optimization";
import {
  researchApi,
  type CurrentEnvironment,
  type ExperimentDetail,
  type Provenance,
  type RunDetail,
} from "@/features/research/model/registry";
import {
  buildReport,
  reportDocument,
  reportFilename,
  reproductionsOf,
  saveJson,
  type Drift,
  type PackageChanges,
  type ReportRow,
  type ReportSection,
} from "@/features/research/model/reproducibility";
import {
  copyKindOf,
  verdictSummary,
} from "@/features/research/model/runActions";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import {
  Archive,
  ArrowLeft,
  FileJson,
  RefreshCw,
  SearchX,
  TriangleAlert,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

type Load =
  | { status: "loading" }
  | { status: "not-found" }
  | { status: "error"; message: string }
  | {
      status: "ready";
      run: RunDetail;
      experiment: ExperimentDetail | null;
      current: CurrentEnvironment | null;
      currentError: string;
      artifacts: ArtifactSummary[] | null;
    };

const DRIFT: Record<Drift, { label: string; tone: Tone }> = {
  same: { label: "Same", tone: "pass" },
  changed: { label: "Changed", tone: "warn" },
  unknown: { label: "Not compared", tone: "neutral" },
};

function Value({
  row,
  value,
  missing,
}: {
  row: ReportRow;
  value: string | null | undefined;
  missing: string;
}) {
  if (value == null) return <span className="muted">{missing}</span>;
  return row.hash ? <HashValue value={value} label={row.label} /> : value;
}

function SectionTable({
  section,
  currentKnown,
}: {
  section: ReportSection;
  currentKnown: boolean;
}) {
  return (
    <div className="table-scroll xd-table xd-table-full">
      <table>
        <caption className="sr-only">{section.title}</caption>
        <thead>
          <tr>
            <th scope="col">Fact</th>
            <th scope="col">Recorded by the run</th>
            {section.compared ? (
              <>
                <th scope="col">Current environment</th>
                <th scope="col">Drift</th>
              </>
            ) : null}
          </tr>
        </thead>
        <tbody>
          {section.rows.map((row) => (
            <tr
              key={row.id}
              className={row.drift === "changed" ? "is-marked" : undefined}
            >
              <th scope="row">{row.label}</th>
              <td className="xd-wrap">
                <Value row={row} value={row.recorded} missing="Not recorded" />
              </td>
              {section.compared ? (
                <>
                  <td className="xd-wrap">
                    <Value
                      row={row}
                      value={row.current}
                      missing={currentKnown ? "Not recorded" : "Unavailable"}
                    />
                  </td>
                  <td>
                    <StatusBadge
                      tone={DRIFT[row.drift ?? "unknown"].tone}
                      label={DRIFT[row.drift ?? "unknown"].label}
                    />
                  </td>
                </>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const errorOf = (error: unknown) =>
  error instanceof ApiError
    ? error
    : new ApiError((error as Error)?.message || "Unexpected error.", 0);

function provenanceOf(run: RunDetail): Provenance | null {
  return hasProvenance(run.provenance) ? run.provenance : null;
}

/** The run's installed packages, and how they differ from the current ones. */
function PackageDetails({
  recorded,
  changes,
}: {
  recorded: string[] | null;
  changes: PackageChanges | null;
}) {
  if (!recorded) return null;
  const differ = changes
    ? changes.added.length + changes.removed.length + changes.changed.length
    : 0;
  return (
    <>
      {changes && differ ? (
        <details className="xd-details rx-details" open>
          <summary>
            {differ} package {differ === 1 ? "difference" : "differences"} from
            the current environment
          </summary>
          <ul className="rx-packages">
            {changes.changed.map((item) => (
              <li key={`c-${item.name}`}>
                {item.name}: {item.from} recorded, {item.to} now
              </li>
            ))}
            {changes.removed.map((item) => (
              <li key={`r-${item}`}>{item}: recorded, not installed now</li>
            ))}
            {changes.added.map((item) => (
              <li key={`a-${item}`}>{item}: installed now, not recorded</li>
            ))}
          </ul>
        </details>
      ) : null}
      <details className="xd-details rx-details">
        <summary>Installed packages ({recorded.length})</summary>
        <ul className="rx-packages">
          {recorded.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </details>
    </>
  );
}

/** PRD §6.3 "Reproducibility Report": one run's environment, and its drift. */
export default function ReproducibilityReport() {
  const { runId = "" } = useParams();
  const [state, setState] = useState<Load>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  const load = useCallback(async () => {
    let run: RunDetail;
    try {
      run = await researchApi.getRun(runId);
    } catch (e) {
      const error = errorOf(e);
      return error.status === 404 || error.status === 422
        ? ({ status: "not-found" } as const)
        : ({ status: "error", message: error.message } as const);
    }
    const [experiment, current, artifacts] = await Promise.allSettled([
      researchApi.get(run.experiment_id),
      researchApi.environment(run.id),
      artifactApi.list({ run: run.id }),
    ]);
    return {
      status: "ready",
      run,
      experiment: experiment.status === "fulfilled" ? experiment.value : null,
      current: current.status === "fulfilled" ? current.value : null,
      currentError:
        current.status === "rejected" ? errorOf(current.reason).message : "",
      artifacts:
        artifacts.status === "fulfilled" ? artifacts.value.artifacts : null,
    } as const;
  }, [runId]);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    void load().then((next) => {
      if (!cancelled) setState(next);
    });
    return () => {
      cancelled = true;
    };
  }, [load, attempt]);

  const ready = state.status === "ready" ? state : null;
  const report = useMemo(
    () => (ready ? buildReport(ready.run, ready.current) : null),
    [ready],
  );
  const copies = useMemo(
    () =>
      ready?.experiment
        ? reproductionsOf(ready.experiment.runs, ready.run.id)
        : [],
    [ready],
  );

  if (state.status === "loading")
    return (
      <div className="page xd rx-page">
        <Loading label="Building the reproducibility report…" />
      </div>
    );

  if (state.status === "not-found")
    return (
      <div className="page xd rx-page">
        <h1 className="sr-only">Reproducibility Report</h1>
        <EmptyState
          icon={<SearchX size={28} />}
          title="Run not found"
          description="It may have been deleted with its experiment, or the link is incomplete."
        >
          <Link className="button secondary" to="/research">
            Back to the research registry
          </Link>
        </EmptyState>
      </div>
    );

  if (state.status === "error")
    return (
      <div className="page xd rx-page">
        <h1 className="sr-only">Reproducibility Report</h1>
        <EmptyState
          icon={<TriangleAlert size={28} />}
          title="The report could not be built"
          description={state.message}
        >
          <button
            type="button"
            className="button primary"
            onClick={() => setAttempt((n) => n + 1)}
          >
            <RefreshCw size={15} aria-hidden="true" />
            Try again
          </button>
        </EmptyState>
      </div>
    );

  const { run, experiment, current, currentError, artifacts } = state;
  const status = RUN_STATUS[run.status];
  const ownVerdict = run.reproduction
    ? verdictSummary(run.reproduction, copyKindOf(run))
    : null;
  const original = run.rerun_of
    ? experiment?.runs.find((r) => r.id === run.rerun_of)
    : undefined;
  const drift = report!.drift;
  const exportReport = () =>
    saveJson(
      reportFilename(run),
      reportDocument(run, current, report!, copies),
    );

  return (
    <div className="page xd rx-page">
      <header className="xd-header">
        <Link
          to={`/research/${encodeURIComponent(run.experiment_id)}`}
          className="text-link xd-back rx-back"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          {experiment
            ? `Experiment #${experiment.number}: ${experiment.title}`
            : "Back to the experiment"}
        </Link>
        <div className="page-eyebrow">
          {experiment ? `EXPERIMENT #${experiment.number} · ` : ""}RUN #
          {run.number}
        </div>
        <div className="xd-title-row">
          <div className="xd-title-block">
            <h1>Reproducibility Report</h1>
            <ul className="xd-meta" aria-label="Run details">
              <li>{RUN_KIND[run.kind]}</li>
              <li>
                <StatusBadge tone={status.tone} label={status.label} />
              </li>
              <li>Finished {formatTimestamp(run.finished_at)}</li>
            </ul>
          </div>
          <div className="xd-inline-actions">
            <button
              type="button"
              className="button primary small"
              onClick={exportReport}
              disabled={!report!.recorded}
            >
              <FileJson size={14} aria-hidden="true" />
              Export JSON
            </button>
            <Link
              className="button secondary small"
              to={`/research/artifacts?run=${encodeURIComponent(run.id)}`}
            >
              <Archive size={14} aria-hidden="true" />
              Artifacts of this run
            </Link>
          </div>
        </div>
      </header>

      {!report!.recorded ? (
        <div className="xd-notices">
          <Notice tone="warn" title="This run recorded no provenance.">
            Only a completed run records its environment, data and
            configuration. {run.error ?? ""}
          </Notice>
        </div>
      ) : null}

      <section className="xd-card" aria-labelledby="rx-summary-title">
        <div className="xd-card-head">
          <h2 id="rx-summary-title">Summary</h2>
        </div>
        {report!.recorded ? (
          current ? (
            <div className="xd-repro-verdict">
              <StatusBadge
                tone={drift.changed.length ? "warn" : "pass"}
                size="large"
                label={drift.changed.length ? "Drift" : "No drift"}
              />
              <p>
                {drift.changed.length
                  ? `${drift.changed.length} of ${drift.compared} compared facts differ from this API server's environment: ${drift.changed.join(", ")}.`
                  : `The ${drift.compared} compared facts match this API server's environment.`}
                {drift.unknown
                  ? ` ${drift.unknown} could not be compared: the run did not record them, or they cannot be read here.`
                  : ""}
              </p>
            </div>
          ) : (
            <p className="xd-hint" role="status">
              The current environment could not be read, so drift is not shown.{" "}
              {currentError}
            </p>
          )
        ) : null}
        {ownVerdict ? (
          <div className="xd-repro-verdict">
            <StatusBadge
              tone={ownVerdict.tone}
              size="large"
              label={ownVerdict.label}
            />
            <p>
              {ownVerdict.text}
              {original ? ` Original: run #${original.number}.` : ""}
            </p>
          </div>
        ) : null}
        <p className="xd-hint">
          Drift compares what the run recorded with what this API server would
          record now.
          {current?.worker === "external"
            ? " Runs execute in a separate worker, which Compose builds from the same image."
            : ""}{" "}
          A reproduction pins the data, not the code: it reports a changed
          engine or environment as a changed input.
        </p>
      </section>

      {report!.sections.map((section) => (
        <section
          key={section.id}
          className="xd-card"
          aria-labelledby={`rx-${section.id}-title`}
        >
          <div className="xd-card-head">
            <h2 id={`rx-${section.id}-title`}>{section.title}</h2>
            {section.compared ? (
              <p className="xd-hint">Compared with the current environment</p>
            ) : null}
          </div>
          <SectionTable section={section} currentKnown={!!current} />
          {section.id === "environment" ? (
            <PackageDetails
              recorded={provenanceOf(run)?.packages?.items ?? null}
              changes={report!.packages}
            />
          ) : null}
          {section.id === "configuration" && run.spec?.experiment ? (
            <details className="xd-details rx-details">
              <summary>Configuration snapshot (JSON)</summary>
              <pre className="rx-json">
                {JSON.stringify(run.spec.experiment, null, 2)}
              </pre>
            </details>
          ) : null}
        </section>
      ))}

      <section className="xd-card" aria-labelledby="rx-copies-title">
        <div className="xd-card-head">
          <h2 id="rx-copies-title">Reproductions</h2>
        </div>
        {copies.length ? (
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">
                Completed reproductions and re-runs of this run
              </caption>
              <thead>
                <tr>
                  <th scope="col">Run</th>
                  <th scope="col">Kind</th>
                  <th scope="col">Verdict</th>
                  <th scope="col">Changed inputs</th>
                  <th scope="col">Finished</th>
                </tr>
              </thead>
              <tbody>
                {copies.map((copy) => {
                  const verdict = verdictSummary(
                    copy.reproduction!,
                    copyKindOf(copy),
                  );
                  return (
                    <tr key={copy.id}>
                      <th scope="row">
                        <Link
                          className="text-link"
                          to={`/research/runs/${encodeURIComponent(copy.id)}/report`}
                        >
                          Run #{copy.number}
                        </Link>
                      </th>
                      <td>{RUN_KIND[copy.kind]}</td>
                      <td>
                        <StatusBadge
                          tone={verdict.tone}
                          label={verdict.label}
                        />
                      </td>
                      <td className="xd-wrap">
                        {verdict.changed.length
                          ? verdict.changed.join(", ")
                          : "None"}
                      </td>
                      <td>{formatTimestamp(copy.finished_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="xd-hint">
            {run.kind === "run"
              ? "Not reproduced yet. Reproduce it from its experiment page."
              : "Reproductions are made of an original run, not of a copy."}
          </p>
        )}
      </section>

      <section className="xd-card" aria-labelledby="rx-artifacts-title">
        <div className="xd-card-head">
          <h2 id="rx-artifacts-title">Artifacts</h2>
          <Link
            className="text-link rx-link"
            to={`/research/artifacts?run=${encodeURIComponent(run.id)}`}
          >
            Open in the Artifact Explorer
          </Link>
        </div>
        <p className="xd-hint">
          The run&rsquo;s lineage: what it produced, and the research notes,
          validation reports and risk reports linked to it.
        </p>
        {artifacts === null ? (
          <p className="xd-hint" role="status">
            The artifacts could not be listed.
          </p>
        ) : artifacts.length ? (
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">
                Artifacts in this run&rsquo;s lineage
              </caption>
              <thead>
                <tr>
                  <th scope="col">Kind</th>
                  <th scope="col">SHA-256</th>
                  <th scope="col" className="num">
                    Size
                  </th>
                  <th scope="col">Created</th>
                </tr>
              </thead>
              <tbody>
                {artifacts.map((artifact) => (
                  <tr key={artifact.id}>
                    <th scope="row">
                      <Link
                        className="text-link"
                        to={`/research/artifacts?run=${encodeURIComponent(run.id)}&artifact=${encodeURIComponent(artifact.id)}`}
                      >
                        {artifact.label}
                      </Link>
                    </th>
                    <td>
                      <HashValue value={artifact.sha256} label="SHA-256" />
                    </td>
                    <td className="num">{formatBytes(artifact.size)}</td>
                    <td>{formatTimestamp(artifact.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="xd-hint">No artifact is linked to this run.</p>
        )}
      </section>
    </div>
  );
}
