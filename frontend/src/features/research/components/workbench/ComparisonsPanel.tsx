import { DataTable, type Column } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  DataBadge,
  LoadFailure,
  PanelHeading,
  Pager,
  usePageOffset,
} from "@/features/research/components/workbench/ui";
import {
  formatMetric,
  formatTimestamp,
} from "@/features/research/model/experiment";
import {
  compareHref,
  MAX_COMPARE,
  RUN_KIND,
} from "@/features/research/model/optimization";
import {
  datasetVersion,
  PAGE_SIZE,
  runLink,
  toggleRun,
  workbenchApi,
  type HubRun,
} from "@/features/research/model/workbench";
import { Loading } from "@/shared/components/ui";
import { Scale } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

const runName = (run: HubRun) =>
  `${RUN_KIND[run.kind] ?? run.kind} #${run.number} of #${run.experiment.number} ${run.experiment.title}`;

export type ChosenRun = { id: string; name: string };

/**
 * Experiment Comparison (PRD §6.3): pick completed runs from any experiments.
 * The comparison page shows it too (labs M18A), starting from the runs it
 * compares, so any run can be swapped for another: another run of the same
 * experiment, or a run on another dataset or strategy version.
 */
export default function ComparisonsPanel({
  initial = [],
  title = "Experiment Comparison",
}: {
  initial?: ChosenRun[];
  title?: string;
}) {
  const [offset, setOffset] = usePageOffset();
  const page = useLoad(
    () => workbenchApi.runs({ offset, limit: PAGE_SIZE, status: "completed" }),
    `runs:${offset}`,
  );
  const data = page.data;
  // The choice survives paging: a run on page 2 can join one on page 1.
  const [chosen, setChosen] = useState<ChosenRun[]>(initial);
  const ids = chosen.map((item) => item.id);
  const toggle = (run: HubRun) => {
    const next = toggleRun(ids, run.id);
    setChosen((current) =>
      next.map(
        (id) =>
          current.find((item) => item.id === id) ?? {
            id,
            name: runName(run),
          },
      ),
    );
  };
  const full = ids.length >= MAX_COMPARE;
  const columns: Column<HubRun>[] = [
    {
      key: "pick",
      header: "Compare",
      cell: (run) => (
        <input
          type="checkbox"
          className="wb-check"
          checked={ids.includes(run.id)}
          disabled={full && !ids.includes(run.id)}
          aria-label={`Compare ${runName(run)}`}
          onChange={() => toggle(run)}
        />
      ),
    },
    {
      key: "run",
      header: "Run",
      cell: (run) => {
        const link = runLink(run);
        return (
          <span className="wb-stack">
            <span>
              {RUN_KIND[run.kind] ?? run.kind} #{run.number}
            </span>
            <Link to={link.to}>{link.label}</Link>
          </span>
        );
      },
      value: (run) => run.number,
    },
    {
      key: "experiment",
      header: "Experiment",
      cell: (run) => (
        <Link to={`/research/${encodeURIComponent(run.experiment.id)}`}>
          #{run.experiment.number} {run.experiment.title}
        </Link>
      ),
      value: (run) => run.experiment.number,
    },
    {
      key: "strategy",
      header: "Strategy",
      cell: (run) =>
        run.strategy.name
          ? `${run.strategy.name} v${run.strategy.version ?? "?"}`
          : "—",
      value: (run) => run.strategy.name,
      secondary: true,
    },
    {
      key: "sharpe",
      header: "Sharpe (full sample)",
      cell: (run) =>
        run.kind === "study" ? "—" : formatMetric(run.metrics?.sharpe, "ratio"),
      value: (run) => (run.kind === "study" ? null : run.metrics?.sharpe),
      align: "right",
    },
    {
      key: "data",
      header: "Data",
      cell: (run) => <DataBadge dataset={run.dataset} />,
      value: (run) => (run.dataset.synthetic ? 1 : 0),
    },
    {
      key: "dataset",
      header: "Dataset version",
      cell: (run) => datasetVersion(run.dataset),
      value: (run) => datasetVersion(run.dataset),
      secondary: true,
    },
    {
      key: "finished",
      header: "Finished",
      cell: (run) => formatTimestamp(run.finished_at),
      value: (run) => run.finished_at,
      secondary: true,
    },
  ];
  const ready = ids.length >= 2;
  return (
    <section className="wb-panel" aria-labelledby="wb-compare-title">
      <PanelHeading id="wb-compare" title={title}>
        Choose 2 to {MAX_COMPARE} completed runs from any experiments, then open
        them side by side. The comparison shows each run's versions and
        settings, and its in-sample and out-of-sample figures apart. A study
        stands for its best configuration.
      </PanelHeading>
      <div className="wb-compare-bar" aria-live="polite">
        <span>
          {ids.length
            ? `${ids.length} chosen: ${chosen.map((item) => item.name).join("; ")}`
            : "No run chosen yet."}
          {full ? ` That is the most a comparison takes.` : ""}
        </span>
        <span className="wb-compare-actions">
          {ids.length ? (
            <button
              type="button"
              className="button secondary small"
              onClick={() => setChosen([])}
            >
              Clear
            </button>
          ) : null}
          {ready ? (
            <Link
              className="button primary small"
              to={compareHref({ runs: ids })}
            >
              <Scale size={15} aria-hidden="true" />
              Compare {ids.length} runs
            </Link>
          ) : (
            <span className="muted">Choose at least two.</span>
          )}
        </span>
      </div>
      {page.error && !data ? (
        <LoadFailure what="The runs" message={page.error} retry={page.reload} />
      ) : !data ? (
        <Loading label="Loading runs…" />
      ) : (
        <>
          <DataTable
            caption="Completed runs to compare"
            columns={columns}
            rows={data.runs}
            rowKey={(run) => run.id}
            emptyTitle="No completed runs yet"
            emptyBody="Run an experiment in the Research Registry; once two runs have completed, compare them here."
          />
          <Pager
            total={data.total}
            offset={data.offset}
            limit={data.limit}
            noun="runs"
            onOffset={setOffset}
          />
        </>
      )}
    </section>
  );
}
