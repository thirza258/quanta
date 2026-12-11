import "@/features/research/experiment-detail.css";
import "@/features/research/model-registry.css";
import {
  StageBadge,
  SyntheticBadge,
} from "@/features/research/components/models/StageBadge";
import {
  HashValue,
  Notice,
  SectionHeading,
} from "@/features/research/components/experiment/ui";
import {
  formatTimestamp,
  shortHash,
} from "@/features/research/model/experiment";
import {
  approvalRows,
  compareVersionsHref,
  describeEvent,
  evidenceLine,
  featureRows,
  gateSummary,
  HELD_STAGES,
  LIFECYCLE,
  modelApi,
  rollbackPlan,
  SELECTION,
  STAGE,
  stageActions,
  stageCounts,
  toggleVersion,
  type HeldStage,
  type ModelDetail as Detail,
  type ModelStage,
  type ModelVersion,
  type ValidationReport,
} from "@/features/research/model/modelRegistry";
import { formatTrialParams } from "@/features/research/model/optimization";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import { decimal, percent } from "@/shared/lib/format";
import {
  Boxes,
  History,
  Scale,
  SearchX,
  TriangleAlert,
  Undo2,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

type Load =
  | { status: "loading" }
  | { status: "not-found" }
  | { status: "error"; message: string }
  | { status: "ready"; model: Detail };

const messageOf = (e: unknown, fallback: string) =>
  e instanceof ApiError ? e.message : fallback;

/** One model: its versions, stages, lineage, validation reports and history (labs M8). */
export default function ModelDetail() {
  const { modelId = "" } = useParams();
  const [state, setState] = useState<Load>({ status: "loading" });
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [selected, setSelected] = useState<number[]>([]);

  const load = useCallback(async () => {
    try {
      const model = await modelApi.get(modelId);
      setState({ status: "ready", model });
    } catch (e) {
      if (e instanceof ApiError && e.status === 404)
        setState({ status: "not-found" });
      else
        setState({
          status: "error",
          message: messageOf(e, "The model could not be loaded."),
        });
    }
  }, [modelId]);

  useEffect(() => {
    setState({ status: "loading" });
    setSelected([]);
    void load();
  }, [load]);

  const act = async (change: () => Promise<Detail>) => {
    setBusy(true);
    setActionError("");
    try {
      setState({ status: "ready", model: await change() });
    } catch (e) {
      setActionError(messageOf(e, "The change could not be made."));
      void load();
    } finally {
      setBusy(false);
    }
  };

  const back = (
    <Link className="button secondary" to="/models">
      Model registry
    </Link>
  );
  if (state.status === "loading")
    return (
      <div className="page xd">
        <Loading label="Opening the model…" />
      </div>
    );
  if (state.status === "not-found")
    return (
      <div className="page xd">
        <EmptyState
          icon={<SearchX size={28} />}
          title="This model was not found."
          description="It may belong to another account, or the link is wrong."
        >
          {back}
        </EmptyState>
      </div>
    );
  if (state.status === "error")
    return (
      <div className="page xd">
        <EmptyState
          icon={<TriangleAlert size={28} />}
          title="The model could not be loaded."
          description={state.message}
        >
          {back}
        </EmptyState>
      </div>
    );

  const { model } = state;
  const counts = stageCounts(model.versions);
  return (
    <div className="page xd model-detail">
      <div className="page-eyebrow">
        <span className="green-dot" />
        MODEL REGISTRY
      </div>
      <h1>{model.name}</h1>
      <Description model={model} busy={busy} onSave={act} />
      <Notice tone="info">{model.notice}</Notice>
      {actionError ? (
        <Notice tone="fail" onDismiss={() => setActionError("")}>
          {actionError}
        </Notice>
      ) : null}

      <section className="xd-section" aria-labelledby="lifecycle-title">
        <SectionHeading
          id="lifecycle"
          eyebrow="LIFECYCLE"
          title="Where each version stands"
          description={`${gateSummary(model.gate)} Staging and Production-ready hold one version at a time.`}
        />
        <ol className="model-lifecycle">
          {LIFECYCLE.map((stage) => (
            <li key={stage} className={counts[stage] ? "is-filled" : undefined}>
              <StageBadge stage={stage} />
              <small>
                {counts[stage]} {counts[stage] === 1 ? "version" : "versions"}
              </small>
            </li>
          ))}
          <li className="is-aside">
            <StageBadge stage="archived" />
            <small>
              {counts.archived} {counts.archived === 1 ? "version" : "versions"}
            </small>
          </li>
        </ol>
        <div className="xd-grid-2">
          {HELD_STAGES.map((stage) => (
            <Holder
              key={stage}
              model={model}
              stage={stage}
              busy={busy}
              onRollback={(reason) =>
                act(() => modelApi.rollback(model.id, stage, reason))
              }
            />
          ))}
        </div>
      </section>

      <section className="xd-section" aria-labelledby="versions-title">
        <SectionHeading
          id="versions"
          eyebrow="VERSIONS"
          title={`${model.versions.length} ${model.versions.length === 1 ? "version" : "versions"}`}
          description="Each version fixes one configuration of the experiment's strategy and keeps the run that trained it."
        />
        <div className="xd-inline-actions model-compare-bar">
          <span className="xd-hint">
            {selected.length
              ? `Selected: ${[...selected]
                  .sort((a, b) => a - b)
                  .map((n) => `v${n}`)
                  .join(", ")}`
              : "Tick two or more versions to compare them side by side."}
          </span>
          {selected.length >= 2 ? (
            <Link
              className="button secondary small"
              to={compareVersionsHref(model.id, selected)}
            >
              <Scale size={13} aria-hidden="true" />
              Compare {selected.length} versions
            </Link>
          ) : null}
        </div>
        {model.versions.map((version) => (
          <VersionCard
            key={version.id}
            version={version}
            model={model}
            busy={busy}
            selected={selected.includes(version.version)}
            onSelect={() =>
              setSelected((list) => toggleVersion(list, version.version))
            }
            onMove={(to, reason) =>
              act(() =>
                modelApi.transition(
                  model.id,
                  version.version,
                  to,
                  reason,
                  version.stage,
                ),
              )
            }
          />
        ))}
      </section>

      <section className="xd-section" aria-labelledby="history-title">
        <SectionHeading
          id="history"
          eyebrow="AUDIT TRAIL"
          title="Stage history"
          description="Every registration and change of stage, newest first. Rows are never edited."
        />
        <div className="table-scroll xd-table xd-table-full">
          <table>
            <caption className="sr-only">Stage history</caption>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Change</th>
                <th scope="col">Reason</th>
                <th scope="col">When</th>
              </tr>
            </thead>
            <tbody>
              {model.history.map((event) => (
                <tr key={event.number}>
                  <td className="num">{event.number}</td>
                  <td>{describeEvent(event)}</td>
                  <td className="xd-wrap">{event.reason || "—"}</td>
                  <td>{formatTimestamp(event.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Description({
  model,
  busy,
  onSave,
}: {
  model: Detail;
  busy: boolean;
  onSave: (change: () => Promise<Detail>) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(model.description);
  if (!editing)
    return (
      <div className="xd-inline-actions model-description">
        <p className="page-subtitle">
          {model.description || "No description."}
        </p>
        <button
          type="button"
          className="button secondary small"
          onClick={() => {
            setText(model.description);
            setEditing(true);
          }}
        >
          Edit description
        </button>
      </div>
    );
  return (
    <form
      className="model-description"
      onSubmit={(event) => {
        event.preventDefault();
        void onSave(() => modelApi.describe(model.id, text)).then(() =>
          setEditing(false),
        );
      }}
    >
      <label className="xd-study-editor">
        Description
        <textarea
          rows={3}
          maxLength={2000}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <div className="xd-inline-actions">
        <button type="submit" className="button primary small" disabled={busy}>
          Save
        </button>
        <button
          type="button"
          className="button secondary small"
          onClick={() => setEditing(false)}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}

function Holder({
  model,
  stage,
  busy,
  onRollback,
}: {
  model: Detail;
  stage: HeldStage;
  busy: boolean;
  onRollback: (reason: string) => void;
}) {
  const [reason, setReason] = useState("");
  const holder = model.holders[stage];
  const plan = rollbackPlan(model, stage);
  return (
    <div className="xd-card">
      <div className="xd-card-head">
        <h3>{STAGE[stage].label}</h3>
        {holder != null ? (
          <StageBadge stage={stage} />
        ) : (
          <span className="xd-hint">empty</span>
        )}
      </div>
      <p className="xd-hint">
        {holder != null
          ? `Held by version ${holder}.`
          : "No version holds this stage."}{" "}
        {STAGE[stage].hint}.
      </p>
      {plan ? (
        <form
          className="model-rollback"
          onSubmit={(event) => {
            event.preventDefault();
            onRollback(reason);
            setReason("");
          }}
        >
          <p className="xd-hint">{plan}</p>
          <label className="sr-only" htmlFor={`rollback-${stage}`}>
            Reason for the rollback
          </label>
          <input
            id={`rollback-${stage}`}
            placeholder="Reason (recorded in the history)"
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <button
            type="submit"
            className="button secondary small"
            disabled={busy}
          >
            <Undo2 size={13} aria-hidden="true" />
            Roll back to v{model.rollback[stage]}
          </button>
        </form>
      ) : null}
    </div>
  );
}

function VersionCard({
  version,
  model,
  busy,
  selected,
  onSelect,
  onMove,
}: {
  version: ModelVersion;
  model: Detail;
  busy: boolean;
  selected: boolean;
  onSelect: () => void;
  onMove: (to: ModelStage, reason: string) => void;
}) {
  const [reason, setReason] = useState("");
  const actions = stageActions(version, model.holders);
  const order = version.schema.parameters.map((p) => p.name);
  const run = version.run;
  return (
    <article
      className="xd-card model-version"
      aria-labelledby={`v${version.version}-title`}
    >
      <div className="xd-card-head">
        <h3 id={`v${version.version}-title`}>Version {version.version}</h3>
        <div className="xd-inline-actions">
          <StageBadge stage={version.stage} />
          {version.synthetic ? <SyntheticBadge /> : null}
          <label className="model-select">
            <input type="checkbox" checked={selected} onChange={onSelect} />
            Compare
          </label>
        </div>
      </div>
      <p className="xd-mono-line">
        {SELECTION[version.selection]}
        {version.trial ? ` #${version.trial.number}` : ""} ·{" "}
        {formatTrialParams(version.parameters, order)} · registered{" "}
        {formatTimestamp(version.created_at)}
      </p>
      {version.note ? <p className="xd-hint">{version.note}</p> : null}

      <dl className="model-lineage">
        <div>
          <dt>Training experiment</dt>
          <dd>
            <Link to={`/research/${version.experiment.id}`}>
              #{version.experiment.number} {version.experiment.title}
            </Link>
          </dd>
        </div>
        <div>
          <dt>Training run</dt>
          <dd>
            {run.kind === "study" ? "Study" : "Run"} #{run.number} ·{" "}
            <a href={`/api/v1/research/runs/${run.id}`}>stored results</a>
          </dd>
        </div>
        {version.trial ? (
          <div>
            <dt>Study trial</dt>
            <dd>
              Trial #{version.trial.number} ·{" "}
              <a href={`/api/v1/research/runs/${run.id}/trials`}>trial table</a>
            </dd>
          </div>
        ) : null}
        <div>
          <dt>Dataset version</dt>
          <dd>
            {version.dataset.label ?? version.dataset.key} v
            {version.dataset.version} ·{" "}
            <HashValue value={version.dataset.sha256} label="dataset SHA-256" />
          </dd>
        </div>
        <div>
          <dt>Strategy version</dt>
          <dd>
            {version.strategy.name} v{version.strategy.version} ·{" "}
            <HashValue
              value={version.strategy.sha256}
              label="strategy SHA-256"
            />
          </dd>
        </div>
        <div>
          <dt>Features</dt>
          <dd>
            <ul className="model-artifacts">
              {featureRows(version.signature.input).map((feature) => (
                <li key={feature.name} title={feature.definition || undefined}>
                  <code>{feature.name}</code>
                  {feature.detail ? ` · ${feature.detail}` : ""}
                </li>
              ))}
            </ul>
            {version.signature.input.features_note ? (
              <p className="xd-hint">{version.signature.input.features_note}</p>
            ) : null}
          </dd>
        </div>
        <div>
          <dt>Code revision</dt>
          <dd>
            {version.code_revision.commit
              ? shortHash(version.code_revision.commit)
              : "not recorded"}
          </dd>
        </div>
        <div>
          <dt>Environment</dt>
          <dd>
            lockfile{" "}
            <HashValue
              value={version.environment.lockfile_sha256 as string | null}
              label="lockfile SHA-256"
            />{" "}
            · engine ABI {String(version.environment.engine_abi ?? "—")}
          </dd>
        </div>
        <div>
          <dt>Artifacts</dt>
          <dd>
            <ul className="model-artifacts">
              {version.artifacts.map((artifact) => (
                <li key={artifact.id}>
                  {artifact.kind.replace(/_/g, " ")} ·{" "}
                  <HashValue value={artifact.sha256} label={artifact.kind} />
                </li>
              ))}
            </ul>
          </dd>
        </div>
      </dl>

      <Report report={version.evaluation} minimum={model.gate.min_oos_bars} />
      <GateChecks version={version} />

      {actions.length ? (
        <form
          className="model-actions"
          onSubmit={(event) => event.preventDefault()}
        >
          <label className="sr-only" htmlFor={`reason-${version.version}`}>
            Reason for the change of stage
          </label>
          <input
            id={`reason-${version.version}`}
            placeholder="Reason (recorded in the history)"
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <div className="xd-inline-actions">
            {actions.map((action) => (
              <button
                key={action.to}
                type="button"
                className={`button ${action.kind === "promote" ? "primary" : "secondary"} small`}
                disabled={busy || action.disabled}
                title={action.note ?? undefined}
                onClick={() => {
                  onMove(action.to, reason);
                  setReason("");
                }}
              >
                {action.label}
              </button>
            ))}
          </div>
          {actions
            .filter((action) => action.note)
            .map((action) => (
              <p
                key={action.to}
                className={`xd-hint${action.disabled ? " is-error" : ""}`}
              >
                {action.label}: {action.note}
              </p>
            ))}
        </form>
      ) : null}
    </article>
  );
}

/**
 * Each check of the approval gate on this version, with its value and
 * threshold, and why it fails (labs M18A). An approval already given stands
 * when the gate tightens later; its record keeps the thresholds it met.
 */
function GateChecks({ version }: { version: ModelVersion }) {
  const rows = approvalRows(version.approval);
  const records = version.approval.records ?? [];
  if (!rows.length && !records.length) return null;
  const failed = rows.filter((row) => row.reason);
  return (
    <details
      className="model-report"
      open={failed.length > 0 && version.stage === "validation"}
    >
      <summary>
        <Scale size={14} aria-hidden="true" />
        Approval gate ·{" "}
        {version.approval.ready
          ? "every check passes"
          : `${failed.length} ${failed.length === 1 ? "check fails" : "checks fail"}`}
      </summary>
      {rows.length ? (
        <div className="table-scroll xd-table xd-table-full">
          <table>
            <caption className="sr-only">
              Approval checks of version {version.version}
            </caption>
            <thead>
              <tr>
                <th scope="col">Check</th>
                <th scope="col">Value</th>
                <th scope="col">Threshold</th>
                <th scope="col">Result</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <th scope="row">{row.label}</th>
                  <td>{row.value}</td>
                  <td>{row.threshold}</td>
                  <td className={`model-check is-${row.tone}`}>{row.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {failed.length ? (
        <ul className="xd-hint is-error">
          {failed.map((row) => (
            <li key={row.id}>{row.reason}</li>
          ))}
        </ul>
      ) : null}
      {records.map((record) => (
        <p key={record.id} className="xd-hint">
          Approved {formatTimestamp(record.approved_at)} (history #
          {record.event}). {gateSummary(record.gate, "The gate then needed")}
        </p>
      ))}
      {records.length && !version.approval.ready ? (
        <p className="xd-hint">
          The gate is stricter now than when this version was approved. The
          approval stands; the gate applies to new approvals.
        </p>
      ) : null}
    </details>
  );
}

function Report({
  report,
  minimum,
}: {
  report: ValidationReport;
  minimum: number;
}) {
  const found = report.out_of_sample;
  const trials = report.trials;
  return (
    <details className="model-report">
      <summary>
        <Boxes size={14} aria-hidden="true" />
        Validation report · {evidenceLine(report)}
      </summary>
      {found ? (
        <p className="xd-hint">
          {found.label}: {found.bars} bars from {found.span.start} to{" "}
          {found.span.end}; approval needs {minimum}. Sharpe{" "}
          {decimal(found.metrics.sharpe ?? null)}, CAGR{" "}
          {percent(found.metrics.cagr ?? null)}, maximum drawdown{" "}
          {percent(found.metrics.max_drawdown ?? null)}.
        </p>
      ) : (
        <p className="xd-hint is-error">{report.missing}</p>
      )}
      {report.sources.length > 1 ? (
        <ul className="xd-hint">
          {report.sources.slice(1).map((source) => (
            <li key={source.source}>
              Also {source.label}: {source.bars} bars, Sharpe{" "}
              {decimal(source.metrics.sharpe ?? null)}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="xd-hint">
        Look-ahead test:{" "}
        {report.look_ahead.passed == null
          ? "not run for this trial"
          : report.look_ahead.passed
            ? "passed"
            : "failed"}
        .{report.risk ? ` Research risk: ${report.risk.toLowerCase()}.` : ""}
        {report.deflated_sharpe
          ? ` Deflated Sharpe ratio ${percent(report.deflated_sharpe.dsr)} over ${report.deflated_sharpe.trials} trials.`
          : ""}
        {report.pbo != null
          ? ` Probability of backtest overfitting ${percent(report.pbo)}.`
          : ""}
      </p>
      <p className="xd-hint">
        <History size={12} aria-hidden="true" /> Trials: {trials.run} in this
        run, {trials.prior_trials} earlier
        {trials.deflation_n != null
          ? `, ${trials.deflation_n} counted by its deflated Sharpe ratio`
          : ""}
        . At registration, {trials.at_registration.total} distinct
        configurations of this strategy had been tried (
        {trials.at_registration.runs} in runs,{" "}
        {trials.at_registration.study_trials} in study trials).
      </p>
      {trials.undercounted ? (
        <p className="xd-hint is-error">
          More configurations have been tried since this run, so its deflated
          Sharpe ratio understates the multiple-testing penalty. Run the
          experiment again to deflate over the whole search.
        </p>
      ) : null}
      {report.dataset.synthetic ? (
        <p className="xd-hint">
          Trained and validated on synthetic data: {report.dataset.label}.
        </p>
      ) : null}
    </details>
  );
}
