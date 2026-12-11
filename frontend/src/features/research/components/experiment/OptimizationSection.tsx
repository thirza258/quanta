import type {
  ExperimentDetail,
  ObjectiveView,
  ParetoFront,
  RunSummary,
  StudyAcquisition,
  StudyAlgorithm,
  StudyDiagnostics,
  StudyObjective,
  StudyRecovery,
  StudyRequest,
  Trial,
  TrialTable,
} from "@/features/research/model/registry";
import { researchApi } from "@/features/research/model/registry";
import {
  ACQUISITIONS,
  ALGORITHMS,
  type Axis,
  bestSoFar,
  clampInteger,
  compareHref,
  defaultStartupTrials,
  describeAcquisition,
  formatTrialParams,
  frontLine,
  COST_LIMITS,
  GP_LIMITS,
  HALVING_ALGORITHMS,
  HALVING_LIMITS,
  gpRequest,
  historyNote,
  isStudy,
  OBJECTIVES,
  PARALLEL_ALGORITHMS,
  parameterAxis,
  parameterPoints,
  paretoPoints,
  parseConstraints,
  parseSpace,
  rangesFromGrid,
  scale,
  spaceFromGrid,
  STUDY_LIMITS,
  studyRecovery,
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
import { decimal, percent } from "@/shared/lib/format";
import { LoaderCircle, Play, Scale } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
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
  // The Research Workbench links a study as `?study=<run id>#optimization`.
  const [params] = useSearchParams();
  const [selected, setSelected] = useState<string | null>(() =>
    params.get("study"),
  );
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
  const [second, setSecond] = useState<StudyObjective>("turnover");
  const [third, setThird] = useState<StudyObjective | "">("");
  const [trials, setTrials] = useState(20);
  const [seed, setSeed] = useState(0);
  const [parallelism, setParallelism] = useState(1);
  const [wallSeconds, setWallSeconds] = useState<number>(
    STUDY_LIMITS.defaultWallSeconds,
  );
  const [retries, setRetries] = useState<number>(STUDY_LIMITS.defaultRetries);
  const [reduction, setReduction] = useState<number>(
    HALVING_LIMITS.defaultReduction,
  );
  const [minSteps, setMinSteps] = useState<number>(
    HALVING_LIMITS.defaultMinSteps,
  );
  const [costMultiplier, setCostMultiplier] = useState<number>(
    COST_LIMITS.default,
  );
  const [acquisition, setAcquisition] = useState<StudyAcquisition>("ei");
  const [xi, setXi] = useState<number>(GP_LIMITS.defaultXi);
  const [kappa, setKappa] = useState<number>(GP_LIMITS.defaultKappa);
  // Blank: the server's default, a third of the trials from 2 to 10.
  const [startup, setStartup] = useState("");
  const [space, setSpace] = useState(() =>
    JSON.stringify(rangesFromGrid(experiment.spec), null, 2),
  );
  const [constraints, setConstraints] = useState("");
  const [maxTurnover, setMaxTurnover] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const parsed = parseSpace(space);
  const about = ALGORITHMS.find((a) => a.id === algorithm)?.note;
  const several = algorithm === "nsga2";
  const objectives: StudyObjective[] = several
    ? [objective, second, ...(third ? [third] : [])]
    : [objective];
  const distinct = new Set(objectives).size === objectives.length;
  const parallel = PARALLEL_ALGORITHMS.includes(algorithm);
  const gaussian = algorithm === "gp";
  const halving = HALVING_ALGORITHMS.includes(algorithm);
  const costed = objectives.includes("cost_adjusted_return");
  const acquired = ACQUISITIONS.find((a) => a.id === acquisition);

  const submit = async () => {
    if (!parsed.ok || busy || !distinct) return;
    setBusy(true);
    setError("");
    try {
      const turnover = maxTurnover.trim() ? Number(maxTurnover) : null;
      const request: StudyRequest = {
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
        max_wall_seconds: clampInteger(
          wallSeconds,
          STUDY_LIMITS.minWallSeconds,
          STUDY_LIMITS.maxWallSeconds,
          STUDY_LIMITS.defaultWallSeconds,
        ),
        // Only the Optuna-driven algorithms ask several trials at once.
        parallelism: parallel ? parallelism : 1,
        retries,
      };
      if (several) request.objectives = objectives;
      if (halving)
        request.halving = {
          reduction_factor: reduction,
          min_steps: minSteps,
        };
      if (costed && costMultiplier !== COST_LIMITS.default)
        request.cost_multiplier = costMultiplier;
      if (gaussian)
        Object.assign(
          request,
          gpRequest({
            acquisition,
            xi,
            kappa,
            startupTrials: startup.trim() ? Number(startup) : null,
          }),
        );
      const run = await researchApi.startStudy(experiment.id, request);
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
          {several ? "First objective" : "Objective"}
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
        {several ? (
          <>
            <label>
              Second objective
              <select
                value={second}
                onChange={(event) =>
                  setSecond(event.target.value as StudyObjective)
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
              Third objective (optional)
              <select
                value={third}
                onChange={(event) =>
                  setThird(event.target.value as StudyObjective | "")
                }
              >
                <option value="">none</option>
                {OBJECTIVES.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label} ({o.direction})
                  </option>
                ))}
              </select>
            </label>
          </>
        ) : null}
        {gaussian ? (
          <>
            <label title={acquired?.note}>
              Acquisition function
              <select
                value={acquisition}
                onChange={(event) =>
                  setAcquisition(event.target.value as StudyAcquisition)
                }
              >
                {ACQUISITIONS.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.label}
                  </option>
                ))}
              </select>
            </label>
            {acquired?.parameter === "kappa" ? (
              <label title="Standard deviations added to the predicted value. A larger kappa explores more.">
                Kappa (0 to {GP_LIMITS.maxKappa})
                <input
                  type="number"
                  min={0}
                  max={GP_LIMITS.maxKappa}
                  step="any"
                  value={kappa}
                  onChange={(event) => setKappa(Number(event.target.value))}
                />
              </label>
            ) : (
              <label title="The improvement over the best so far that counts, in standard deviations of the observed values. A larger xi explores more.">
                Xi (0 to {GP_LIMITS.maxXi})
                <input
                  type="number"
                  min={0}
                  max={GP_LIMITS.maxXi}
                  step="any"
                  value={xi}
                  onChange={(event) => setXi(Number(event.target.value))}
                />
              </label>
            )}
            <label title="Random trials before the Gaussian process proposes them.">
              Random startup trials
              <input
                type="number"
                min={GP_LIMITS.minStartup}
                max={GP_LIMITS.maxStartup}
                placeholder={String(defaultStartupTrials(trials))}
                value={startup}
                onChange={(event) => setStartup(event.target.value)}
              />
            </label>
          </>
        ) : null}
        <label>
          Trials
          <input
            type="number"
            min={1}
            max={STUDY_LIMITS.maxTrials}
            value={trials}
            onChange={(event) =>
              setTrials(
                clampInteger(
                  Number(event.target.value),
                  1,
                  STUDY_LIMITS.maxTrials,
                  1,
                ),
              )
            }
          />
        </label>
        <label>
          Wall-time budget (seconds)
          <input
            type="number"
            min={STUDY_LIMITS.minWallSeconds}
            max={STUDY_LIMITS.maxWallSeconds}
            value={wallSeconds}
            onChange={(event) =>
              setWallSeconds(Number(event.target.value) || 0)
            }
            onBlur={() =>
              setWallSeconds((value) =>
                clampInteger(
                  value,
                  STUDY_LIMITS.minWallSeconds,
                  STUDY_LIMITS.maxWallSeconds,
                  STUDY_LIMITS.defaultWallSeconds,
                ),
              )
            }
          />
        </label>
        <label title="Trials asked and evaluated at once. Part of the trial sequence: the same seed with another value proposes other trials.">
          Parallel trials{parallel ? "" : " (TPE, Hyperband, NSGA-II, GP)"}
          <input
            type="number"
            min={1}
            max={STUDY_LIMITS.maxParallelism}
            value={parallelism}
            disabled={!parallel}
            onChange={(event) =>
              setParallelism(
                clampInteger(
                  Number(event.target.value),
                  1,
                  STUDY_LIMITS.maxParallelism,
                  1,
                ),
              )
            }
          />
        </label>
        <label title="A failed trial runs again up to this many times. A strategy that raises for some parameters raises again.">
          Retries of a failed trial
          <input
            type="number"
            min={0}
            max={STUDY_LIMITS.maxRetries}
            value={retries}
            onChange={(event) =>
              setRetries(
                clampInteger(
                  Number(event.target.value),
                  0,
                  STUDY_LIMITS.maxRetries,
                  STUDY_LIMITS.defaultRetries,
                ),
              )
            }
          />
        </label>
        {halving ? (
          <>
            <label title="Each rung keeps the best 1/η of its trials and gives them η times the steps.">
              Halving rate η
              <input
                type="number"
                min={HALVING_LIMITS.minReduction}
                max={HALVING_LIMITS.maxReduction}
                value={reduction}
                onChange={(event) =>
                  setReduction(
                    clampInteger(
                      Number(event.target.value),
                      HALVING_LIMITS.minReduction,
                      HALVING_LIMITS.maxReduction,
                      HALVING_LIMITS.defaultReduction,
                    ),
                  )
                }
              />
            </label>
            <label title="The walk-forward steps a trial is evaluated on at the first rung.">
              Steps at the first rung
              <input
                type="number"
                min={1}
                max={HALVING_LIMITS.maxMinSteps}
                value={minSteps}
                onChange={(event) =>
                  setMinSteps(
                    clampInteger(
                      Number(event.target.value),
                      1,
                      HALVING_LIMITS.maxMinSteps,
                      HALVING_LIMITS.defaultMinSteps,
                    ),
                  )
                }
              />
            </label>
          </>
        ) : null}
        {costed ? (
          <label title="Multiplies commission and slippage in the cost-adjusted return, so a study can select under harsher costs than the experiment's.">
            Cost multiplier
            <input
              type="number"
              min={COST_LIMITS.min}
              max={COST_LIMITS.max}
              step={0.5}
              value={costMultiplier}
              onChange={(event) => {
                const value = Number(event.target.value);
                setCostMultiplier(
                  Number.isFinite(value)
                    ? Math.min(
                        COST_LIMITS.max,
                        Math.max(COST_LIMITS.min, value),
                      )
                    : COST_LIMITS.default,
                );
              }}
            />
          </label>
        ) : null}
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
      {!distinct ? (
        <p className="xd-hint is-error">Choose different objectives.</p>
      ) : null}
      <p className="xd-hint">
        A guest runs at most {STUDY_LIMITS.guestTrials} trials and{" "}
        {STUDY_LIMITS.guestWallSeconds} seconds; an account,{" "}
        {STUDY_LIMITS.maxTrials} trials and {STUDY_LIMITS.maxWallSeconds}{" "}
        seconds. The research run deadline still applies.
      </p>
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
          disabled={running || busy || !parsed.ok || !distinct}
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
  // The short labels of the form; the server's carry a longer explanation.
  const objectives: ObjectiveView[] = (
    results?.objectives ??
    (settings?.objectives ?? [settings?.objective ?? "sharpe"]).map((id) => ({
      metric: id,
      direction: OBJECTIVES.find((o) => o.id === id)?.direction ?? "maximize",
      label: id,
    }))
  ).map((o) => ({
    ...o,
    label: OBJECTIVES.find((known) => known.id === o.metric)?.label ?? o.label,
  }));
  const several = objectives.length > 1;
  const curve = bestSoFar(table.trials, direction);
  const counts = trialCounts(table.trials);
  const best = results?.best ?? null;
  const front = results?.pareto_front ?? null;
  const status = RUN_STATUS[table.run.status];
  const recovery = studyRecovery(table.run.provenance);
  const finished = table.run.status === "completed";
  const acquisition = describeAcquisition(settings);
  return (
    <div className="xd-study">
      <p className="xd-mono-line">
        Study #{run.number} ·{" "}
        {ALGORITHMS.find((a) => a.id === settings?.algorithm)?.label ??
          settings?.algorithm}{" "}
        · {objectives.map((o) => `${o.label} (${o.direction})`).join(" and ")} ·
        {acquisition ? ` ${acquisition} ·` : ""} seed {settings?.seed} ·{" "}
        {counts.complete + counts.failed + counts.pruned} of{" "}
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
          {counts.running ? ` · ${counts.running} running` : ""}
          {counts.interrupted ? ` · ${counts.interrupted} interrupted` : ""}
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
      {recovery ? <RecoveryNote recovery={recovery} /> : null}
      {best && finished ? (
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
      {front && front.members.length && finished ? (
        <div className="xd-inline-actions model-register-entry">
          <RegisterModel
            runId={run.id}
            trials={front.members.map((member) => ({
              number: member.number,
              label: `#${member.number}: ${formatTrialParams(member.params, order)} · ${formatValues(member.values)}`,
            }))}
            bestTrial={null}
            hint="A multi-objective study has no single best trial. Choose one from its Pareto front by its validation values."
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
      {results?.diagnostics ? (
        <DiagnosticsNote found={results.diagnostics} several={several} />
      ) : null}
      {several ? (
        <ParetoView
          trials={table.trials}
          objectives={objectives}
          front={front}
          order={order}
        />
      ) : null}
      <BestSoFarChart curve={curve} />
      <ParameterPlots
        trials={table.trials}
        order={order}
        settings={settings}
        objectives={objectives}
      />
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
                {several ? "Objectives" : "Objective"}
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
              const meta = TRIAL_STATUS[trial.status] ?? TRIAL_STATUS.failed;
              const note = historyNote(trial.history);
              const marked =
                trial.number === best?.number ||
                front?.members.some((m) => m.number === trial.number);
              return (
                <tr
                  key={trial.number}
                  className={marked ? "is-marked" : undefined}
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
                    {note ? (
                      <span
                        className="xd-hint"
                        title={trial.history
                          ?.map((e) =>
                            e.error
                              ? `attempt ${e.attempt}: ${e.error}`
                              : `attempt ${e.attempt}: ${e.outcome}`,
                          )
                          .join("\n")}
                      >
                        {" "}
                        {note}
                      </span>
                    ) : null}
                  </td>
                  <td className="xd-mono-line">
                    {formatTrialParams(trial.params, order)}
                  </td>
                  <td className="num">
                    {several && trial.objective_values
                      ? formatValues(trial.objective_values)
                      : decimal(trial.value, 3)}
                  </td>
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

const formatValues = (values: (number | null)[]) =>
  values.map((v) => decimal(v, 3)).join(" · ");

/** What a resumed attempt recovered (labs M14). */
function RecoveryNote({ recovery }: { recovery: StudyRecovery }) {
  const rerun = recovery.interrupted.length;
  return (
    <Notice tone="info" title={`Resumed in attempt ${recovery.attempt}`}>
      {recovery.replayed} stored{" "}
      {recovery.replayed === 1 ? "trial was" : "trials were"} replayed, not run
      again.{" "}
      {rerun
        ? `Trial${rerun === 1 ? "" : "s"} ${recovery.interrupted.map((n) => `#${n}`).join(", ")} had been interrupted and ran again. `
        : ""}
      {recovery.diverged_at != null
        ? `The search proposed other parameters from trial #${recovery.diverged_at}, so the trials stored from there were dropped and run afresh.`
        : "The results equal those of an uninterrupted study with the same seed."}
    </Notice>
  );
}

/** The deflated Sharpe ratio and PBO over the study's own trials (labs M14). */
function DiagnosticsNote({
  found,
  several,
}: {
  found: StudyDiagnostics;
  several: boolean;
}) {
  const { trials } = found;
  const dsr = found.deflated_sharpe;
  const pbo = found.pbo;
  return (
    <div className="xd-study-importance">
      <h4>Overfitting checks over this study's trials</h4>
      <p className="xd-hint">
        N = {trials.total} trials: {trials.study} distinct configurations that
        completed or failed here, and {trials.prior} tried before with this
        strategy. Both checks use the validation window only.
      </p>
      <ul className="xd-hint">
        <li>
          Deflated Sharpe ratio
          {several
            ? ": one per Pareto-front trial, in the front's table."
            : null}
          {several ? null : " of the best trial: "}
          {several
            ? null
            : dsr.status === "completed"
              ? `${percent(dsr.dsr)}: the probability that its true Sharpe ratio beats the best of ${dsr.trials} skill-less tries (${decimal(dsr.expected_max_sharpe, 2)} annualized).`
              : `not computed: ${dsr.reason}`}
        </li>
        <li>
          Probability of backtest overfitting:{" "}
          {pbo.status === "completed"
            ? `${percent(pbo.pbo)} across ${pbo.configurations} configurations (CSCV, ${pbo.blocks} blocks): how often the in-sample winner falls below the median out of sample.`
            : `not computed: ${pbo.reason}`}
        </li>
      </ul>
    </div>
  );
}

/** The Pareto scatter and the front's trials (labs M14). */
function ParetoView({
  trials,
  objectives,
  front,
  order,
}: {
  trials: Trial[];
  objectives: ObjectiveView[];
  front: ParetoFront | null;
  order: string[];
}) {
  const [axes, setAxes] = useState<[number, number]>([0, 1]);
  const [xi, yi] = axes;
  const numbers = front?.members.map((m) => m.number) ?? [];
  const points = paretoPoints(trials, numbers, xi, yi);
  const line = frontLine(points, objectives[xi].direction);
  const pairs: [number, number][] =
    objectives.length > 2
      ? [
          [0, 1],
          [0, 2],
          [1, 2],
        ]
      : [[0, 1]];
  return (
    <div className="xd-study-pareto">
      <div className="xd-card-head">
        <h4>Pareto front</h4>
        {pairs.length > 1 ? (
          <label className="xd-hint">
            Axes{" "}
            <select
              value={`${xi}-${yi}`}
              onChange={(event) => {
                const [a, b] = event.target.value.split("-").map(Number);
                setAxes([a, b]);
              }}
            >
              {pairs.map(([a, b]) => (
                <option key={`${a}-${b}`} value={`${a}-${b}`}>
                  {objectives[a].label} vs {objectives[b].label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      <Scatter
        label={`${objectives[yi].label} against ${objectives[xi].label} for ${points.length} complete trials, ${line.length} on the front.`}
        xAxis={{
          kind: "linear",
          min: Math.min(...points.map((p) => p.x)),
          max: Math.max(...points.map((p) => p.x)),
        }}
        xLabel={`${objectives[xi].label} (${objectives[xi].direction})`}
        yLabel={`${objectives[yi].label} (${objectives[yi].direction})`}
        points={points.map((p) => ({
          key: p.number,
          x: p.x,
          y: p.y,
          tone: !p.feasible ? "infeasible" : p.onFront ? "front" : "other",
          title: `#${p.number}: ${decimal(p.x, 3)}, ${decimal(p.y, 3)}${p.feasible ? "" : " (infeasible)"}`,
        }))}
        line={line}
        height={240}
      />
      <p className="xd-figcaption">
        Each dot is a complete trial on the validation data. Filled dots form
        the front: no other feasible trial is at least as good on every
        objective. Hollow red dots broke a result constraint.
      </p>
      {front ? (
        <div className="table-scroll xd-table">
          <table>
            <caption>
              {front.size} trial{front.size === 1 ? "" : "s"} on the front.{" "}
              {front.evaluated < front.size
                ? `The first ${front.evaluated} by ${objectives[0].label} were run once on the test window. `
                : "Each was run once on the test window. "}
              A registered version reports its own test-window result. Choose on
              these validation values: choosing by test results would select on
              the test window.
            </caption>
            <thead>
              <tr>
                <th scope="col">Trial</th>
                <th scope="col">Parameters</th>
                {objectives.map((o) => (
                  <th key={o.metric} scope="col" className="num">
                    {o.label}
                  </th>
                ))}
                <th scope="col" className="num">
                  Deflated Sharpe
                </th>
              </tr>
            </thead>
            <tbody>
              {front.members.map((member) => (
                <tr key={member.number}>
                  <th scope="row">#{member.number}</th>
                  <td className="xd-mono-line">
                    {formatTrialParams(member.params, order)}
                    {member.causal === false ? " · look-ahead detected" : ""}
                  </td>
                  {member.values.map((value, i) => (
                    <td key={objectives[i]?.metric ?? i} className="num">
                      {decimal(value, 3)}
                    </td>
                  ))}
                  <td className="num">
                    {member.deflated_sharpe.status === "completed"
                      ? percent(member.deflated_sharpe.dsr)
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}

/** The objective against each parameter's value, one small plot per parameter. */
function ParameterPlots({
  trials,
  order,
  settings,
  objectives,
}: {
  trials: Trial[];
  order: string[];
  settings: TrialTable["study"];
  objectives: ObjectiveView[];
}) {
  const [index, setIndex] = useState(0);
  const objective = objectives[index] ?? objectives[0];
  const plots = order
    .map((name) => ({ name, points: parameterPoints(trials, name, index) }))
    .filter((plot) => plot.points.length >= 2);
  if (!plots.length) return null;
  return (
    <div className="xd-study-space">
      <div className="xd-card-head">
        <h4>Search space: {objective.label} by parameter value</h4>
        {objectives.length > 1 ? (
          <label className="xd-hint">
            Objective{" "}
            <select
              value={index}
              onChange={(event) => setIndex(Number(event.target.value))}
            >
              {objectives.map((o, i) => (
                <option key={o.metric} value={i}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      <div className="xd-study-plots">
        {plots.map(({ name, points }) => {
          const axis = parameterAxis(
            points,
            settings?.search_space[name]?.choices,
          );
          return (
            <figure key={name} className="xd-figure">
              <Scatter
                label={`${objective.label} against ${name} for ${points.length} complete trials.`}
                xAxis={axis}
                xLabel={name}
                yLabel={objective.label}
                points={points.map((p) => ({
                  key: p.number,
                  x: p.x,
                  y: p.value,
                  tone: p.feasible ? "other" : "infeasible",
                  title: `#${p.number}: ${name}=${p.x}, ${decimal(p.value, 3)}${p.feasible ? "" : " (infeasible)"}`,
                }))}
                height={170}
              />
            </figure>
          );
        })}
      </div>
      <p className="xd-figcaption">
        One dot per complete trial, on the validation data. Hollow red dots
        broke a result constraint. A clear slope or a narrow good band shows
        where the objective is sensitive to the parameter.
      </p>
    </div>
  );
}

type ScatterPoint = {
  key: number;
  x: number | string;
  y: number;
  tone: "front" | "other" | "infeasible";
  title: string;
};

const PLOT_WIDTH = 360;
const LEFT = 46;
const BOTTOM = 34;
const EDGE = 12;

/** A small SVG scatter: a linear or banded x axis and a linear y axis. */
function Scatter({
  label,
  xAxis,
  xLabel,
  yLabel,
  points,
  line,
  height,
}: {
  label: string;
  xAxis: Axis;
  xLabel: string;
  yLabel: string;
  points: ScatterPoint[];
  line?: { x: number; y: number }[];
  height: number;
}) {
  if (!points.length) return null;
  const ys = points.map((p) => p.y);
  let [y0, y1] = [Math.min(...ys), Math.max(...ys)];
  if (y0 === y1) [y0, y1] = [y0 - 1, y1 + 1];
  const y = scale([y0, y1], [height - BOTTOM, EDGE]);
  const inner: [number, number] = [LEFT + 6, PLOT_WIDTH - EDGE];
  const linear =
    xAxis.kind === "linear" ? scale([xAxis.min, xAxis.max], inner) : null;
  const bands = xAxis.kind === "category" ? xAxis.categories : [];
  const band = (inner[1] - inner[0]) / Math.max(1, bands.length);
  const x = (value: number | string) =>
    linear && typeof value === "number"
      ? linear(value)
      : inner[0] + (bands.indexOf(String(value)) + 0.5) * band;
  const path = (line ?? [])
    .map((p, i) => `${i ? "L" : "M"}${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`)
    .join(" ");
  return (
    <svg
      viewBox={`0 0 ${PLOT_WIDTH} ${height}`}
      role="img"
      aria-label={label}
      style={{ width: "100%", height: "auto" }}
    >
      <line
        x1={LEFT}
        x2={PLOT_WIDTH - EDGE}
        y1={height - BOTTOM}
        y2={height - BOTTOM}
        stroke="currentColor"
        strokeOpacity={0.25}
      />
      <line
        x1={LEFT}
        x2={LEFT}
        y1={EDGE}
        y2={height - BOTTOM}
        stroke="currentColor"
        strokeOpacity={0.25}
      />
      <text
        x={LEFT - 4}
        y={EDGE + 4}
        fontSize={10}
        textAnchor="end"
        fill="currentColor"
      >
        {decimal(y1, 2)}
      </text>
      <text
        x={LEFT - 4}
        y={height - BOTTOM}
        fontSize={10}
        textAnchor="end"
        fill="currentColor"
      >
        {decimal(y0, 2)}
      </text>
      {xAxis.kind === "linear" ? (
        <>
          <text
            x={inner[0]}
            y={height - BOTTOM + 13}
            fontSize={10}
            fill="currentColor"
          >
            {decimal(xAxis.min, xAxis.min % 1 === 0 ? 0 : 2)}
          </text>
          <text
            x={inner[1]}
            y={height - BOTTOM + 13}
            fontSize={10}
            textAnchor="end"
            fill="currentColor"
          >
            {decimal(xAxis.max, xAxis.max % 1 === 0 ? 0 : 2)}
          </text>
        </>
      ) : bands.length <= 8 ? (
        bands.map((name, i) => (
          <text
            key={name}
            x={inner[0] + (i + 0.5) * band}
            y={height - BOTTOM + 13}
            fontSize={10}
            textAnchor="middle"
            fill="currentColor"
          >
            {name}
          </text>
        ))
      ) : null}
      <text
        x={(inner[0] + inner[1]) / 2}
        y={height - 4}
        fontSize={10}
        textAnchor="middle"
        fill="currentColor"
        fillOpacity={0.75}
      >
        {xLabel}
      </text>
      <text
        x={12}
        y={(EDGE + height - BOTTOM) / 2}
        fontSize={10}
        textAnchor="middle"
        fill="currentColor"
        fillOpacity={0.75}
        transform={`rotate(-90 12 ${(EDGE + height - BOTTOM) / 2})`}
      >
        {yLabel}
      </text>
      {path ? (
        <path
          d={path}
          fill="none"
          stroke="var(--xd-strategy, #2f855a)"
          strokeWidth={1.5}
          strokeOpacity={0.6}
        />
      ) : null}
      {points.map((p) => (
        <circle
          key={p.key}
          cx={x(p.x)}
          cy={y(p.y)}
          r={p.tone === "front" ? 4 : 3}
          fill={
            p.tone === "front"
              ? "var(--xd-strategy, #2f855a)"
              : p.tone === "other"
                ? "var(--xd-context, #879189)"
                : "none"
          }
          fillOpacity={p.tone === "other" ? 0.7 : 1}
          stroke={p.tone === "infeasible" ? "var(--xd-loss, #b42318)" : "none"}
          strokeWidth={1.5}
        >
          <title>{p.title}</title>
        </circle>
      ))}
    </svg>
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
