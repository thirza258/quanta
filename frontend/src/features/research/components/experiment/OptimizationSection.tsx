import type {
  ExperimentDetail,
  RunSummary,
  StudyAlgorithm,
  StudyObjective,
  TrialTable,
} from "@/features/research/model/registry";
import { researchApi } from "@/features/research/model/registry";
import {
  ALGORITHMS,
  bestSoFar,
  compareHref,
  formatTrialParams,
  isStudy,
  OBJECTIVES,
  parseConstraints,
  parseSpace,
  rangesFromGrid,
  spaceFromGrid,
  TRIAL_STATUS,
  trialCounts,
} from "@/features/research/model/optimization";
import {
  BENCHMARK_METRICS,
  formatMetric,
  formatTimestamp,
  isRunActive,
  RUN_STATUS,
} from "@/features/research/model/experiment";
import { ApiError } from "@/shared/api/client";
import { decimal } from "@/shared/lib/format";
import { LoaderCircle, Play, Scale } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { RegisterModel } from "@/features/research/components/models/RegisterModel";
import { Meter, Notice, SectionHeading, StatusBadge } from "./ui";

const POLL_MS = 1500;

/** Start a hyperparameter study and read its trials (labs M7). */
export function OptimizationSection({
  experiment,
  running,
  onStarted,
}: {
  experiment: ExperimentDetail;
  running: boolean;
  onStarted: (run: RunSummary) => void;
}) {
  const studies = useMemo(
    () => experiment.runs.filter(isStudy).sort((a, b) => b.number - a.number),
    [experiment.runs],
  );
  const [selected, setSelected] = useState<string | null>(null);
  const shown = studies.find((run) => run.id === selected) ?? studies[0];
  return (
    <section
      id="optimization"
      className="xd-section"
      aria-labelledby="optimization-title"
    >
      <SectionHeading
        id="optimization"
        eyebrow="OPTIMIZATION"
        title="Which parameters hold up on data the search never saw?"
        description="A study searches the parameter space on the validation data only. The best configuration is then run once on the untouched test window, so its out-of-sample result is honest."
      />
      <StudyForm
        experiment={experiment}
        running={running}
        onStarted={(run) => {
          setSelected(run.id);
          onStarted(run);
        }}
      />
      {studies.length ? (
        <div className="xd-card">
          <div className="xd-card-head">
            <h3>Studies</h3>
            {studies.length > 1 ? (
              <label className="xd-hint">
                Show{" "}
                <select
                  value={shown?.id}
                  onChange={(event) => setSelected(event.target.value)}
                >
                  {studies.map((run) => (
                    <option key={run.id} value={run.id}>
                      Study #{run.number} · {RUN_STATUS[run.status].label}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
          </div>
          {shown ? (
            <StudyView
              key={shown.id}
              run={shown}
              currentId={experiment.current?.id ?? null}
              title={experiment.title}
            />
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function StudyForm({
  experiment,
  running,
  onStarted,
}: {
  experiment: ExperimentDetail;
  running: boolean;
  onStarted: (run: RunSummary) => void;
}) {
  const [algorithm, setAlgorithm] = useState<StudyAlgorithm>("random");
  const [objective, setObjective] = useState<StudyObjective>("sharpe");
  const [trials, setTrials] = useState(20);
  const [seed, setSeed] = useState(0);
  const [space, setSpace] = useState(() =>
    JSON.stringify(rangesFromGrid(experiment.spec), null, 2),
  );
  const [constraints, setConstraints] = useState("");
  const [maxTurnover, setMaxTurnover] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const parsed = parseSpace(space);
  const about = ALGORITHMS.find((a) => a.id === algorithm)?.note;

  const submit = async () => {
    if (!parsed.ok || busy) return;
    setBusy(true);
    setError("");
    try {
      const turnover = maxTurnover.trim() ? Number(maxTurnover) : null;
      const run = await researchApi.startStudy(experiment.id, {
        algorithm,
        objective,
        search_space: parsed.value,
        constraints: parseConstraints(constraints),
        result_constraints:
          turnover != null && Number.isFinite(turnover)
            ? [{ metric: "turnover", max: turnover }]
            : [],
        seed,
        max_trials: trials,
      });
      onStarted(run);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "The study could not be started.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      className="xd-card xd-study-form"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <div className="xd-card-head">
        <h3>New study</h3>
        <p className="xd-hint">{about}</p>
      </div>
      <div className="xd-study-fields">
        <label>
          Algorithm
          <select
            value={algorithm}
            onChange={(event) => {
              const next = event.target.value as StudyAlgorithm;
              setAlgorithm(next);
              if (next === "grid")
                setSpace(
                  JSON.stringify(spaceFromGrid(experiment.spec), null, 2),
                );
            }}
          >
            {ALGORITHMS.map((a) => (
              <option key={a.id} value={a.id}>
                {a.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Objective
          <select
            value={objective}
            onChange={(event) =>
              setObjective(event.target.value as StudyObjective)
            }
          >
            {OBJECTIVES.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label} ({o.direction})
              </option>
            ))}
          </select>
        </label>
        <label>
          Trials
          <input
            type="number"
            min={1}
            max={200}
            value={trials}
            onChange={(event) => setTrials(Number(event.target.value) || 1)}
          />
        </label>
        <label>
          Seed
          <input
            type="number"
            min={0}
            value={seed}
            onChange={(event) => setSeed(Number(event.target.value) || 0)}
          />
        </label>
        <label>
          Maximum turnover (optional)
          <input
            type="number"
            min={0}
            step="any"
            placeholder="none"
            value={maxTurnover}
            onChange={(event) => setMaxTurnover(event.target.value)}
          />
        </label>
      </div>
      <label className="xd-study-editor">
        Search space (JSON)
        <textarea
          rows={8}
          spellCheck={false}
          value={space}
          onChange={(event) => setSpace(event.target.value)}
          aria-invalid={!parsed.ok}
        />
      </label>
      <div className="xd-inline-actions">
        <button
          type="button"
          className="button secondary small"
          onClick={() =>
            setSpace(JSON.stringify(rangesFromGrid(experiment.spec), null, 2))
          }
        >
          Ranges from the grid
        </button>
        <button
          type="button"
          className="button secondary small"
          onClick={() =>
            setSpace(JSON.stringify(spaceFromGrid(experiment.spec), null, 2))
          }
        >
          The grid's values
        </button>
      </div>
      {!parsed.ok ? <p className="xd-hint is-error">{parsed.error}</p> : null}
      <label className="xd-study-editor">
        Constraints, one per line (such as fast &lt; slow)
        <textarea
          rows={2}
          spellCheck={false}
          value={constraints}
          onChange={(event) => setConstraints(event.target.value)}
        />
      </label>
      {error ? (
        <Notice tone="fail" onDismiss={() => setError("")}>
          {error}
        </Notice>
      ) : null}
      <div className="xd-inline-actions">
        <button
          type="submit"
          className="button primary small"
          disabled={running || busy || !parsed.ok}
        >
          {busy ? (
            <LoaderCircle size={14} className="spin" aria-hidden="true" />
          ) : (
            <Play size={13} fill="currentColor" aria-hidden="true" />
          )}
          Start study
        </button>
        {running ? (
          <span className="xd-hint">
            Wait for the run in progress to finish.
          </span>
        ) : null}
      </div>
    </form>
  );
}

function StudyView({
  run,
  currentId,
  title,
}: {
  run: RunSummary;
  currentId: string | null;
  title: string;
}) {
  const [table, setTable] = useState<TrialTable | null>(null);
  const [error, setError] = useState("");
  const active = isRunActive(run.status);

  useEffect(() => {
    let cancelled = false;
    let timer = 0;
    const load = async () => {
      try {
        const next = await researchApi.trials(run.id);
        if (cancelled) return;
        setTable(next);
        setError("");
        if (isRunActive(next.run.status))
          timer = window.setTimeout(load, POLL_MS);
      } catch (e) {
        if (!cancelled)
          setError(
            e instanceof ApiError
              ? e.message
              : "The trials could not be loaded.",
          );
      }
    };
    void load();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [run.id, run.status]);

  if (error) return <Notice tone="warn">{error}</Notice>;
  if (!table) return <p className="xd-hint">Loading the trials…</p>;
  const settings = table.study;
  const results = table.run.results;
  const order = Object.keys(settings?.search_space ?? {});
  const direction =
    results?.objective.direction ??
    OBJECTIVES.find((o) => o.id === settings?.objective)?.direction ??
    "maximize";
  const curve = bestSoFar(table.trials, direction);
  const counts = trialCounts(table.trials);
  const best = results?.best ?? null;
  const status = RUN_STATUS[table.run.status];
  return (
    <div className="xd-study">
      <p className="xd-mono-line">
        Study #{run.number} ·{" "}
        {ALGORITHMS.find((a) => a.id === settings?.algorithm)?.label ??
          settings?.algorithm}{" "}
        · {OBJECTIVES.find((o) => o.id === settings?.objective)?.label} (
        {direction}) · seed {settings?.seed} · {table.trials.length} of{" "}
        {settings?.max_trials} trials
      </p>
      <div className="xd-inline-actions">
        <StatusBadge
          tone={active ? "active" : status.tone}
          label={status.label}
          title={table.run.error ?? undefined}
        />
        <span className="xd-hint">
          {counts.complete} complete · {counts.pruned} pruned · {counts.failed}{" "}
          failed · {counts.cancelled} cancelled
          {results?.stopped ? ` · stopped by ${results.stopped}` : ""}
        </span>
        {best && currentId && !active ? (
          <Link
            className="button secondary small"
            to={compareHref({ runs: [currentId, run.id] })}
          >
            <Scale size={13} aria-hidden="true" />
            Compare with the current run
          </Link>
        ) : null}
      </div>
      {table.run.error && !active ? (
        <Notice tone="fail">{table.run.error}</Notice>
      ) : null}
      {best && table.run.status === "completed" ? (
        <div className="xd-inline-actions model-register-entry">
          <RegisterModel
            runId={run.id}
            trials={table.trials
              .filter((trial) => trial.status === "complete")
              .map((trial) => ({
                number: trial.number,
                label: `#${trial.number}${trial.number === best.number ? " (best)" : ""}: ${formatTrialParams(trial.params, order)}`,
              }))}
            bestTrial={best.number}
            defaultName={title}
          />
        </div>
      ) : null}
      {best ? (
        <div className="table-scroll xd-table">
          <table>
            <caption>
              Best trial #{best.number}: {formatTrialParams(best.params, order)}
              {best.causal === false
                ? " · look-ahead detected: not valid evidence"
                : ""}
            </caption>
            <thead>
              <tr>
                <th scope="col">Metric</th>
                <th scope="col" className="num">
                  In sample (validation, selected on)
                </th>
                <th scope="col" className="num">
                  Out of sample (test window)
                </th>
              </tr>
            </thead>
            <tbody>
              {BENCHMARK_METRICS.slice(0, 9).map((metric) => (
                <tr key={metric.key}>
                  <th scope="row">{metric.label}</th>
                  <td className="num">
                    {formatMetric(best.selection?.[metric.key], metric.format)}
                  </td>
                  <td className="num">
                    {formatMetric(
                      best.out_of_sample?.[metric.key],
                      metric.format,
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <BestSoFarChart curve={curve} />
      {results?.importance ? (
        results.importance.status === "completed" ? (
          <div className="xd-study-importance">
            <h4>Parameter importance ({results.importance.method})</h4>
            {results.importance.values.map((item) => (
              <div key={item.parameter} className="xd-importance-row">
                <span>{item.parameter}</span>
                <Meter
                  value={item.importance}
                  label={`Importance of ${item.parameter}`}
                />
                <span className="num">{decimal(item.importance, 2)}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="xd-hint">
            Parameter importance skipped: {results.importance.reason}
          </p>
        )
      ) : null}
      <div className="table-scroll xd-table xd-table-full">
        <table>
          <caption className="sr-only">Trials</caption>
          <thead>
            <tr>
              <th scope="col">Trial</th>
              <th scope="col">Status</th>
              <th scope="col">Parameters</th>
              <th scope="col" className="num">
                Objective
              </th>
              <th scope="col" className="num">
                Wall (s)
              </th>
              <th scope="col" className="num">
                CPU (s)
              </th>
              <th scope="col">Recorded</th>
            </tr>
          </thead>
          <tbody>
            {table.trials.map((trial) => {
              const meta = TRIAL_STATUS[trial.status];
              return (
                <tr
                  key={trial.number}
                  className={
                    trial.number === best?.number ? "is-marked" : undefined
                  }
                >
                  <th scope="row">#{trial.number}</th>
                  <td>
                    <StatusBadge
                      tone={meta.tone}
                      label={
                        trial.feasible === false
                          ? `${meta.label}, infeasible`
                          : meta.label
                      }
                      title={
                        trial.error ??
                        (trial.violations.length
                          ? trial.violations.join("; ")
                          : undefined)
                      }
                    />
                  </td>
                  <td className="xd-mono-line">
                    {formatTrialParams(trial.params, order)}
                  </td>
                  <td className="num">{decimal(trial.value, 3)}</td>
                  <td className="num">{decimal(trial.wall_seconds, 2)}</td>
                  <td className="num">{decimal(trial.cpu_seconds, 2)}</td>
                  <td>{formatTimestamp(trial.created_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const WIDTH = 560;
const HEIGHT = 160;
const PAD = 28;

/** The best objective value found after each trial. */
function BestSoFarChart({
  curve,
}: {
  curve: { number: number; best: number | null }[];
}) {
  const points = curve.filter(
    (p): p is { number: number; best: number } => p.best != null,
  );
  if (points.length < 2) return null;
  const xs = curve.map((p) => p.number);
  const ys = points.map((p) => p.best);
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  let [y0, y1] = [Math.min(...ys), Math.max(...ys)];
  if (y0 === y1) [y0, y1] = [y0 - 1, y1 + 1];
  const x = (n: number) =>
    PAD + ((n - x0) / Math.max(1, x1 - x0)) * (WIDTH - 2 * PAD);
  const y = (v: number) =>
    HEIGHT - PAD - ((v - y0) / (y1 - y0)) * (HEIGHT - 2 * PAD);
  const path = points
    .map(
      (p, i) =>
        `${i ? "L" : "M"}${x(p.number).toFixed(1)},${y(p.best).toFixed(1)}`,
    )
    .join(" ");
  return (
    <figure className="xd-figure">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Best objective so far, from ${decimal(points[0].best, 3)} after trial ${points[0].number} to ${decimal(points[points.length - 1].best, 3)} after trial ${points[points.length - 1].number}.`}
        style={{ width: "100%", height: "auto" }}
      >
        <line
          x1={PAD}
          x2={WIDTH - PAD}
          y1={HEIGHT - PAD}
          y2={HEIGHT - PAD}
          stroke="currentColor"
          strokeOpacity={0.25}
        />
        <path
          d={path}
          fill="none"
          stroke="var(--accent, #2f855a)"
          strokeWidth={2}
        />
        <text x={PAD} y={HEIGHT - 8} fontSize={11} fill="currentColor">
          trial {x0}
        </text>
        <text
          x={WIDTH - PAD}
          y={HEIGHT - 8}
          fontSize={11}
          textAnchor="end"
          fill="currentColor"
        >
          trial {x1}
        </text>
        <text x={PAD} y={PAD - 10} fontSize={11} fill="currentColor">
          {decimal(y1, 3)}
        </text>
        <text x={PAD} y={HEIGHT - PAD - 4} fontSize={11} fill="currentColor">
          {decimal(y0, 3)}
        </text>
      </svg>
      <figcaption className="xd-figcaption">
        Best feasible objective after each trial (validation data only).
      </figcaption>
    </figure>
  );
}
