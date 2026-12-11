// The Pipeline Designer (PRD §8.3, §8.2E): start from a template or an earlier run,
// edit the specification as JSON, see every problem and the graph as you type, then
// run it as a lab job. The draft stays in this browser; runs are what the server keeps.
import { Button } from "@/design-system";
import { streamsApi } from "@/features/data/api/client";
import { DatasetPicker } from "@/features/data/components/DatasetPicker";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  DRAFT_KEY,
  fromTemplate,
  graphColumns,
  outputsOf,
  parseSpec,
  specText,
  type PipelineSpec,
  type Validation,
} from "@/features/data/model/streams";
import type { LabJob } from "@/features/labs/api/jobs";
import { LabJobProgress } from "@/features/labs/components/LabJobProgress";
import { ResizableSplit } from "@/features/labs/layout/ResizableSplit";
import { ResetLayout } from "@/features/labs/layout/LabPanels";
import { useLabLayout } from "@/features/labs/layout/useLabLayout";
import { Loading } from "@/shared/components/ui";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

function readDraft(): string {
  try {
    return localStorage.getItem(DRAFT_KEY) ?? "";
  } catch {
    return "";
  }
}

function writeDraft(text: string) {
  try {
    localStorage.setItem(DRAFT_KEY, text);
  } catch {
    // Private mode or a full store: the draft just is not kept.
  }
}

export default function Pipelines() {
  const { datasetId } = useDataLab();
  const layout = useLabLayout("data-lab.pipelines");
  const navigate = useNavigate();
  const templates = useLoad(() => streamsApi.templates(), "stream-templates");
  const [text, setText] = useState(readDraft);
  const [chosen, setChosen] = useState("");
  const [maxEvents, setMaxEvents] = useState(2000);
  const [title, setTitle] = useState("");
  const [check, setCheck] = useState<Validation | null>(null);
  const [checking, setChecking] = useState(false);
  const [job, setJob] = useState<LabJob | null>(null);
  const [running, setRunning] = useState(false);
  const [failure, setFailure] = useState("");

  // First visit: the first template, so the page never opens empty.
  const first = templates.data?.templates[0];
  useEffect(() => {
    if (!text && first) setText(specText(fromTemplate(first, datasetId)));
  }, [text, first, datasetId]);

  useEffect(() => writeDraft(text), [text]);

  const parsed = useMemo(() => parseSpec(text), [text]);

  // Ask the server once typing pauses: it knows every rule, the editor does not.
  useEffect(() => {
    if (!parsed.ok) {
      setCheck(null);
      return;
    }
    let live = true;
    setChecking(true);
    const timer = setTimeout(() => {
      streamsApi
        .validate(parsed.spec)
        .then((answer) => live && setCheck(answer))
        .catch(
          (error: Error) =>
            live &&
            setCheck({
              valid: false,
              errors: [{ path: "", message: error.message }],
            }),
        )
        .finally(() => live && setChecking(false));
    }, 400);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [parsed]);

  const limits = templates.data?.limits;
  const template = templates.data?.templates.find((t) => t.id === chosen);

  function load() {
    if (!template) return;
    setText(specText(fromTemplate(template, datasetId)));
    setFailure("");
  }

  async function run(spec: PipelineSpec) {
    setRunning(true);
    setFailure("");
    try {
      const stored = await streamsApi.start(
        {
          spec,
          max_events: maxEvents,
          ...(title.trim() ? { title: title.trim() } : {}),
        },
        setJob,
      );
      navigate(`/data-lab/streams?run=${encodeURIComponent(stored.id)}`);
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setRunning(false);
      setJob(null);
    }
  }

  if (templates.error) return <div className="dl-error">{templates.error}</div>;
  if (!templates.data)
    return <Loading label="Loading the pipeline templates…" />;

  const columns = parsed.ok ? graphColumns(parsed.spec) : [];
  const valid = parsed.ok && check?.valid === true;
  const canRun =
    valid &&
    !running &&
    maxEvents >= 1 &&
    maxEvents <= (limits?.max_events ?? 0);
  return (
    <>
      <p className="dl-muted">
        A pipeline reads one source (a simulated stream, a replayed dataset
        version or hand-written events), passes it through stages, and writes to
        sinks. It runs on a virtual clock, so the same specification gives the
        same run. Simulated and hand-written streams are never market data.
      </p>
      <div className="dl-toolbar">
        <label>
          Start from
          <select
            value={chosen}
            onChange={(event) => setChosen(event.target.value)}
          >
            <option value="">Choose a template…</option>
            {templates.data.templates.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        <Button size="sm" disabled={!template} onClick={load}>
          Load template
        </Button>
        {template?.needs_dataset ? <DatasetPicker /> : null}
      </div>
      {template ? <p className="dl-muted">{template.description}</p> : null}
      {template?.needs_dataset && !datasetId ? (
        <p className="dl-muted">
          Choose the dataset to replay, then load the template.
        </p>
      ) : null}

      <ResetLayout layout={layout} />
      <ResizableSplit
        label="Editor width"
        share={layout.layout.splits.editor}
        defaultShare={2 / 3}
        onChange={(share) => layout.setSplit("editor", share)}
        start={
          <>
            <label className="dl-spec">
              Specification (JSON)
              <textarea
                rows={22}
                spellCheck={false}
                value={text}
                onChange={(event) => setText(event.target.value)}
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    (event.ctrlKey || event.metaKey) &&
                    canRun &&
                    parsed.ok
                  ) {
                    event.preventDefault();
                    void run(parsed.spec);
                  }
                }}
                aria-keyshortcuts="Control+Enter Meta+Enter"
                aria-invalid={!parsed.ok || check?.valid === false}
                aria-describedby="dl-spec-check"
              />
            </label>
          </>
        }
        end={
          <>
            <div>
              <section className="dl-panel">
                <h2>Check</h2>
                <div id="dl-spec-check" role="status" aria-live="polite">
                  {!parsed.ok ? (
                    <p className="dl-field-error">{parsed.error}</p>
                  ) : checking && !check ? (
                    <p className="dl-muted">Checking…</p>
                  ) : check?.valid ? (
                    <p className="dl-ok">
                      Valid. Runs in this order: {check.order?.join(" → ")}.
                    </p>
                  ) : check ? (
                    <>
                      <p className="dl-field-error">
                        {check.errors.length === 1
                          ? "1 problem"
                          : `${check.errors.length} problems`}
                      </p>
                      <ul className="dl-problems">
                        {check.errors.map((problem, index) => (
                          <li key={`${problem.path}-${index}`}>
                            {problem.path ? <code>{problem.path}</code> : null}{" "}
                            {problem.message}
                          </li>
                        ))}
                      </ul>
                    </>
                  ) : null}
                </div>
              </section>
              <section className="dl-panel">
                <h2>Graph</h2>
                {columns.length ? (
                  <ol className="dl-dag" aria-label="Pipeline graph">
                    {columns.map((column, index) => (
                      <li key={index} className="dl-dag-col">
                        {column.map((node) => {
                          const outputs = parsed.ok
                            ? outputsOf(parsed.spec, node.id)
                            : [];
                          return (
                            <div key={node.id} className="dl-node">
                              <strong>{node.id}</strong>
                              <span>{node.type}</span>
                              {outputs.length ? (
                                <span className="dl-muted">
                                  to {outputs.join(", ")}
                                </span>
                              ) : null}
                            </div>
                          );
                        })}
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="dl-muted">
                    The graph appears once the JSON parses.
                  </p>
                )}
              </section>
            </div>
          </>
        }
      />

      <div className="dl-toolbar">
        <label>
          Source events to read
          <input
            type="number"
            min={1}
            max={limits?.max_events}
            value={maxEvents}
            onChange={(event) => setMaxEvents(Number(event.target.value))}
          />
        </label>
        <label>
          Title (optional)
          <input
            value={title}
            maxLength={120}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <Button
          tone="primary"
          disabled={!canRun}
          aria-keyshortcuts="Control+Enter Meta+Enter"
          onClick={() => parsed.ok && void run(parsed.spec)}
        >
          {running ? "Running…" : "Run pipeline"}
        </Button>
      </div>
      {limits ? (
        <p className="dl-muted">
          A run reads at most {limits.max_events.toLocaleString()} source events
          and stops after {limits.max_wall_ms / 1000} seconds; only a run
          stopped by its event bound is reproducible.
        </p>
      ) : null}
      {job ? <LabJobProgress job={job} /> : null}
      {failure ? <div className="dl-error">{failure}</div> : null}
    </>
  );
}
