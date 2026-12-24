import { Button, PageHeader, StatusBadge } from "@/design-system";
import "@/features/data/data-lab.css";
import { useLoad } from "@/features/data/hooks/useLoad";
import { exercisesApi } from "@/features/labs/api/client";
import { ModeBadge, SyntheticNote } from "@/features/labs/components/bits";
import "@/features/labs/labs.css";
import {
  checkedCriteria,
  checklistProgress,
  clearCriteria,
  toggleCriterion,
} from "@/features/labs/model/checklist";
import {
  exercisesHref,
  LABS,
  lessonLinks,
  requestText,
  resolvePage,
} from "@/features/labs/model/exercises";
import {
  OVERALL,
  prepareLinks,
  slotKey,
  SOURCE_LABELS,
  STATUS_TEXT,
  STATUS_TONE,
} from "@/features/labs/model/grading";
import type {
  DatasetRequirement,
  Evaluation,
  Exercise,
  ExerciseStep,
} from "@/features/labs/model/types";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import { ArrowUpRight, CloudOff, RotateCcw, SearchX } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

const MISSING = "missing" as const;

/** A titled block: h2 under the page's h1, so the outline never skips a level. */
function Panel({
  id,
  title,
  aside,
  children,
}: {
  id: string;
  title: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="dl-panel lx-panel" aria-labelledby={`lx-${id}`}>
      <div className="lx-panel-head">
        <h2 id={`lx-${id}`}>{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

function Lines({ items }: { items: string[] }) {
  return (
    <ul className="lx-lines">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

/** A request as text; focusable, because a long line scrolls sideways. */
function Code({ label, text }: { label: string; text: string }) {
  return (
    <pre className="dl-json lx-code" tabIndex={0} aria-label={label}>
      <code>{text}</code>
    </pre>
  );
}

function Prerequisites({ ids }: { ids: string[] }) {
  return (
    <ul className="lx-lines">
      {lessonLinks(ids).map((lesson) => (
        <li key={lesson.id}>
          {lesson.path ? (
            <>
              <Link className="text-link lx-lesson" to={lesson.path}>
                Lesson {lesson.id} · {lesson.title}
              </Link>
              {lesson.course ? (
                <span className="dl-muted lx-course">{lesson.course}</span>
              ) : null}
            </>
          ) : (
            <span>
              Lesson {lesson.id}{" "}
              <span className="dl-muted">(not in this catalogue)</span>
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function Dataset({
  dataset,
  index,
}: {
  dataset: DatasetRequirement;
  index: number;
}) {
  return (
    <li className="lx-dataset">
      <div className="lx-dataset-head">
        <span>{dataset.name}</span>
        {dataset.synthetic ? (
          <StatusBadge tone="warning" symbol="◇">
            Synthetic
          </StatusBadge>
        ) : null}
      </div>
      {dataset.note ? <p className="dl-muted">{dataset.note}</p> : null}
      <Code
        label={`Request for dataset ${index + 1}`}
        text={requestText(dataset)}
      />
    </li>
  );
}

function Step({ step, index }: { step: ExerciseStep; index: number }) {
  const page = step.page ? resolvePage(step.page) : null;
  const request = requestText(step);
  return (
    <li className="lx-step">
      <span className="lx-step-number" aria-hidden="true">
        {index + 1}
      </span>
      <div className="lx-step-body">
        <p>{step.text}</p>
        {page ? (
          <p className="lx-step-page">
            <Link className="text-link" to={page.to}>
              Open {page.label}
              <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
            {page.concrete ? null : (
              <span className="dl-muted">
                then choose your {page.placeholder} (
                <code className="dl-mono">{page.pattern}</code>)
              </span>
            )}
          </p>
        ) : null}
        {request ? (
          <Code label={`API request of step ${index + 1}`} text={request} />
        ) : null}
      </div>
    </li>
  );
}

function Checklist({ exercise }: { exercise: Exercise }) {
  const { state, update } = useWorkspace();
  const checked = checkedCriteria(state, exercise.id);
  const ticked = new Set(checked);
  const progress = checklistProgress(exercise.evaluation_criteria, checked);
  return (
    <Panel
      id="criteria"
      title="Evaluation criteria"
      aside={
        <span className="dl-muted" role="status">
          {progress.done} of {progress.total} met
        </span>
      }
    >
      <p className="dl-muted lx-intro">
        Tick each criterion your outputs meet. The ticks are saved with your
        workspace: on this device, and in your account once you sign in.
      </p>
      <ul className="lx-criteria">
        {exercise.evaluation_criteria.map((criterion) => (
          <li key={criterion.id}>
            <label>
              <input
                type="checkbox"
                checked={ticked.has(criterion.id)}
                onChange={() =>
                  update((old) =>
                    toggleCriterion(old, exercise.id, criterion.id),
                  )
                }
              />
              <span>
                {criterion.text}{" "}
                <code className="dl-mono lx-criterion-id">{criterion.id}</code>
                {criterion.check ? (
                  <>
                    {" "}
                    <StatusBadge tone="info" symbol="⚙">
                      Graded automatically
                    </StatusBadge>
                  </>
                ) : null}
              </span>
            </label>
          </li>
        ))}
      </ul>
      <Button
        size="sm"
        disabled={!checked.length}
        onClick={() => update((old) => clearCriteria(old, exercise.id))}
      >
        Clear the ticks
      </Button>
    </Panel>
  );
}

function EvaluationResult({ evaluation }: { evaluation: Evaluation }) {
  const overall = OVERALL[evaluation.status];
  return (
    <div className="lx-evaluation">
      <p role="status">
        <StatusBadge tone={overall.tone}>{overall.text}</StatusBadge>{" "}
        <span className="dl-muted">
          {evaluation.counts.pass} passed · {evaluation.counts.fail} failed ·{" "}
          {evaluation.counts.missing} need links · {evaluation.counts.self} to
          assess yourself
        </span>
      </p>
      <ul className="lx-criteria lx-graded">
        {evaluation.criteria.map((criterion) => (
          <li key={criterion.id}>
            <StatusBadge tone={STATUS_TONE[criterion.status]}>
              {STATUS_TEXT[criterion.status]}
            </StatusBadge>{" "}
            <span>{criterion.text}</span>
            <div className="dl-muted lx-detail">{criterion.detail}</div>
          </li>
        ))}
      </ul>
      <p className="dl-muted">{evaluation.note}</p>
    </div>
  );
}

/** Challenge mode: link your own results and let the checks grade them. */
function Grading({ exercise }: { exercise: Exercise }) {
  const slots = exercise.submission ?? [];
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Evaluation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const history = useLoad(
    () => exercisesApi.evaluations(exercise.id),
    `evaluations:${exercise.id}:${result?.id ?? ""}`,
  );
  if (!slots.length) return null;
  const { links, short } = prepareLinks(slots, typed);
  const graded = exercise.evaluation_criteria.filter((c) => c.check).length;
  async function submit() {
    setBusy(true);
    setError(null);
    try {
      setResult(await exercisesApi.evaluate(exercise.id, links));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      setBusy(false);
    }
  }
  const past = history.data?.evaluations ?? [];
  return (
    <Panel
      id="grading"
      title="Grade your results"
      aside={
        <span className="dl-muted">
          {graded} of {exercise.evaluation_criteria.length} criteria graded
          automatically
        </span>
      }
    >
      <p className="dl-muted lx-intro">
        Paste the ids of your own results. Each graded criterion is checked
        against them; the others stay for you to assess. Every evaluation is
        kept with its links.
      </p>
      <div className="lx-slots">
        {slots.map((slot) => {
          const key = slotKey(slot);
          return (
            <label key={key} className="lx-slot">
              <span>
                <strong>{SOURCE_LABELS[slot.source]}</strong>
                {slot.role ? (
                  <code className="dl-mono"> role: {slot.role}</code>
                ) : null}{" "}
                · {slot.text} (at least {slot.min})
              </span>
              <textarea
                rows={2}
                value={typed[key] ?? ""}
                placeholder="One id per line"
                onChange={(event) =>
                  setTyped((old) => ({ ...old, [key]: event.target.value }))
                }
              />
            </label>
          );
        })}
      </div>
      {short.length ? (
        <p className="dl-muted">
          Still short of the minimum: {short.join("; ")}. You can grade now: the
          checks that need them will say so.
        </p>
      ) : null}
      <Button disabled={!links.length || busy} onClick={submit}>
        {busy ? "Grading…" : "Grade"}
      </Button>
      {error ? (
        <p role="alert" className="lx-error">
          {error}
        </p>
      ) : null}
      {result ? <EvaluationResult evaluation={result} /> : null}
      {past.length ? (
        <details className="lx-history">
          <summary>Earlier evaluations ({past.length})</summary>
          <ul className="lx-lines">
            {past.map((item) => (
              <li key={item.id}>
                <StatusBadge tone={OVERALL[item.status].tone}>
                  {item.status}
                </StatusBadge>{" "}
                {item.created_at.replace("T", " ").slice(0, 19)} UTC ·{" "}
                {item.links.length} linked
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </Panel>
  );
}

function ExerciseView({ exercise }: { exercise: Exercise }) {
  const lab = LABS[exercise.lab];
  const labPage = lab ? resolvePage(lab.path) : null;
  const variables = exercise.variables ?? [];
  const constraints = exercise.constraints ?? [];
  return (
    <>
      <PageHeader
        eyebrow={`Lab exercises · ${lab?.label ?? exercise.lab}`}
        title={exercise.title}
        actions={
          <div className="lx-actions">
            <Link className="text-link" to={exercisesHref(exercise.lab)}>
              All exercises of this lab
            </Link>
            {labPage ? (
              <Link className="button secondary small" to={labPage.to}>
                Open {labPage.label}
                <ArrowUpRight size={15} aria-hidden="true" />
              </Link>
            ) : null}
          </div>
        }
      />
      <div className="lx-meta lx-head-meta">
        <ModeBadge mode={exercise.mode} />
        <span>About {exercise.estimated_minutes} min</span>
        {lab ? (
          <span>
            PRD {lab.section}, item {exercise.prd_item}
          </span>
        ) : null}
        {exercise.verified_by ? (
          <span>
            <StatusBadge tone="positive" symbol="✓">
              Tested end to end
            </StatusBadge>{" "}
            <code className="dl-mono">{exercise.verified_by}</code>
          </span>
        ) : null}
      </div>
      <SyntheticNote />
      <div className="lx-grid">
        <Panel id="objectives" title="Learning objectives">
          <Lines items={exercise.learning_objectives} />
        </Panel>
        <Panel id="prerequisites" title="Prerequisite lessons">
          <Prerequisites ids={exercise.prerequisites} />
        </Panel>
      </div>
      <Panel id="datasets" title="Datasets">
        <ul className="lx-datasets">
          {exercise.datasets.map((dataset, index) => (
            <Dataset key={dataset.name} dataset={dataset} index={index} />
          ))}
        </ul>
      </Panel>
      {variables.length ? (
        <Panel id="variables" title="What to vary">
          <p className="dl-muted lx-intro">
            Choose the values yourself and report what changed.
          </p>
          <Lines items={variables} />
        </Panel>
      ) : null}
      {constraints.length ? (
        <Panel id="constraints" title="Constraints">
          <p className="dl-muted lx-intro">Your answer must meet each one.</p>
          <Lines items={constraints} />
        </Panel>
      ) : null}
      <Panel id="steps" title="Steps">
        <ol className="lx-steps">
          {exercise.steps.map((step, index) => (
            <Step key={`${index}:${step.text}`} step={step} index={index} />
          ))}
        </ol>
      </Panel>
      <Panel id="outputs" title="Expected outputs">
        <Lines items={exercise.expected_outputs} />
      </Panel>
      <Checklist exercise={exercise} />
      {exercise.mode === "challenge" ? <Grading exercise={exercise} /> : null}
      <div className="lx-grid">
        <Panel id="failures" title="Common failure modes">
          <Lines items={exercise.failure_modes} />
        </Panel>
        <Panel id="references" title="Further references">
          <ul className="lx-lines">
            {exercise.references.map((reference) => (
              <li key={`${reference.doc}:${reference.cite}`}>
                <code className="dl-mono">{reference.doc}</code>, “
                {reference.cite}”
                {reference.note ? (
                  <span className="dl-muted"> · {reference.note}</span>
                ) : null}
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </>
  );
}

/** One exercise in full: everything content/labs/exercises.schema.json holds. */
export default function ExerciseDetail() {
  const { exerciseId = "" } = useParams();
  const loaded = useLoad<Exercise | typeof MISSING>(
    () =>
      exercisesApi.get(exerciseId).catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 404) return MISSING;
        throw error;
      }),
    exerciseId,
  );
  const exercise = loaded.data;
  return (
    <div className="page dl lx">
      {loaded.loading && !exercise ? (
        <Loading label="Loading the exercise…" />
      ) : loaded.error ? (
        <>
          <PageHeader eyebrow="Lab exercises" title="Exercise" />
          <div role="alert">
            <EmptyState
              icon={<CloudOff size={28} />}
              title="The exercise is unavailable."
              description={loaded.error}
            >
              <button
                type="button"
                className="button secondary"
                onClick={loaded.reload}
              >
                <RotateCcw size={15} />
                Try again
              </button>
            </EmptyState>
          </div>
        </>
      ) : exercise === MISSING ? (
        <>
          <PageHeader eyebrow="Lab exercises" title="Exercise not found" />
          <EmptyState
            icon={<SearchX size={28} />}
            title="No exercise has this address."
            description="It may have been renamed. The list has every exercise of the four labs."
          >
            <Link className="button secondary" to={exercisesHref()}>
              All lab exercises
            </Link>
          </EmptyState>
        </>
      ) : exercise ? (
        <ExerciseView exercise={exercise} />
      ) : null}
    </div>
  );
}
