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
  formatDecay,
  formatMetric,
  formatTimestamp,
} from "@/features/research/model/experiment";
import { RUN_KIND } from "@/features/research/model/optimization";
import {
  isWalkCompleted,
  PAGE_SIZE,
  runLink,
  walkHeadline,
  walkModeLabel,
  workbenchApi,
  type HubWalkCompleted,
  type HubWalkForwardRun,
} from "@/features/research/model/workbench";
import { Loading } from "@/shared/components/ui";
import { useSearchParams } from "react-router-dom";
import { Link } from "react-router-dom";

type Mode = "" | "single" | "nested";
const MODES: [Mode, string][] = [
  ["", "All"],
  ["single", "Single"],
  ["nested", "Nested"],
];

const ratio = (value: number | null | undefined) =>
  formatMetric(value, "ratio");
const pct = (value: number | null | undefined) =>
  formatMetric(value, "percent");

/** The headline result when it completed; otherwise null (its reason shows). */
const done = (row: HubWalkForwardRun): HubWalkCompleted | null => {
  const { result } = walkHeadline(row);
  return isWalkCompleted(result) ? result : null;
};

function Skipped({ row }: { row: HubWalkForwardRun }) {
  const { result } = walkHeadline(row);
  return (
    <span className="muted">
      {result && !isWalkCompleted(result)
        ? `Not run: ${result.reason}`
        : "Not recorded"}
    </span>
  );
}

const columns: Column<HubWalkForwardRun>[] = [
  {
    key: "run",
    header: "Run",
    cell: (row) => {
      const link = runLink(row);
      return (
        <span className="wb-stack">
          <Link to={link.to}>
            {RUN_KIND[row.kind] ?? row.kind} #{row.number}
          </Link>
          <small>
            {row.current ? "Current run · " : ""}
            {link.label}
          </small>
        </span>
      );
    },
    value: (row) => row.number,
  },
  {
    key: "experiment",
    header: "Experiment",
    cell: (row) => (
      <Link to={`/research/${encodeURIComponent(row.experiment.id)}`}>
        #{row.experiment.number} {row.experiment.title}
      </Link>
    ),
    value: (row) => row.experiment.number,
  },
  {
    key: "mode",
    header: "Walk-forward",
    cell: (row) => {
      const walk = done(row);
      return (
        <span className="wb-stack">
          <span>{walkModeLabel(row)}</span>
          <small>
            {walk ? `${walk.mode}, ${walk.folds} folds` : <Skipped row={row} />}
          </small>
        </span>
      );
    },
    value: (row) => walkModeLabel(row),
  },
  {
    key: "is",
    header: "Mean IS Sharpe (in-sample)",
    cell: (row) => ratio(done(row)?.mean_in_sample_sharpe),
    value: (row) => done(row)?.mean_in_sample_sharpe,
    align: "right",
    secondary: true,
  },
  {
    key: "oos",
    header: "OOS Sharpe (out-of-sample)",
    cell: (row) => ratio(done(row)?.out_of_sample.sharpe),
    value: (row) => done(row)?.out_of_sample.sharpe,
    align: "right",
  },
  {
    key: "return",
    header: "OOS return",
    cell: (row) => pct(done(row)?.out_of_sample.total_return),
    value: (row) => done(row)?.out_of_sample.total_return,
    align: "right",
  },
  {
    key: "drawdown",
    header: "OOS max drawdown",
    cell: (row) => pct(done(row)?.out_of_sample.max_drawdown),
    value: (row) => done(row)?.out_of_sample.max_drawdown,
    align: "right",
    secondary: true,
  },
  {
    key: "decay",
    header: "Decay",
    cell: (row) => formatDecay(done(row)?.decay),
    value: (row) => done(row)?.decay,
    align: "right",
    secondary: true,
  },
  {
    key: "folds",
    header: "Positive OOS folds",
    cell: (row) => {
      const walk = done(row);
      return walk ? `${walk.positive_folds} of ${walk.folds}` : "—";
    },
    value: (row) => done(row)?.positive_folds,
    align: "right",
    secondary: true,
  },
  {
    key: "data",
    header: "Data",
    cell: (row) => <DataBadge dataset={row.dataset} />,
    value: (row) => (row.dataset.synthetic ? 1 : 0),
  },
  {
    key: "finished",
    header: "Finished",
    cell: (row) => formatTimestamp(row.finished_at),
    value: (row) => row.finished_at,
    secondary: true,
  },
];

/** Walk-Forward Validation (PRD §6.3): completed runs across experiments. */
export default function WalkForwardPanel() {
  const [params, setParams] = useSearchParams();
  const raw = params.get("mode");
  const mode: Mode = raw === "single" || raw === "nested" ? raw : "";
  const [offset, setOffset] = usePageOffset();
  const page = useLoad(
    () =>
      workbenchApi.walkForward({
        offset,
        limit: PAGE_SIZE,
        mode: mode || undefined,
      }),
    `walk-forward:${mode}:${offset}`,
  );
  const data = page.data;
  const choose = (next: Mode) =>
    setParams((current) => {
      const query = new URLSearchParams(current);
      if (next) query.set("mode", next);
      else query.delete("mode");
      query.delete("offset");
      return query;
    });
  return (
    <section className="wb-panel" aria-labelledby="wb-walk-title">
      <PanelHeading id="wb-walk" title="Walk-Forward Validation">
        Completed runs that asked for a walk-forward, newest first. Each fold
        chooses its configuration on its training window (in-sample) and is
        scored on the next window it never saw (out-of-sample, OOS). A nested
        walk-forward also tunes inside each training window, and leads the row
        when the run has one. Decay compares the OOS Sharpe ratio with the
        in-sample one.
      </PanelHeading>
      <div
        className="wb-filter"
        role="group"
        aria-label="Filter by walk-forward mode"
      >
        {MODES.map(([value, label]) => (
          <button
            key={label}
            type="button"
            className={`button small ${mode === value ? "primary" : "secondary"}`}
            aria-pressed={mode === value}
            onClick={() => choose(value)}
          >
            {label}
          </button>
        ))}
      </div>
      {page.error && !data ? (
        <LoadFailure
          what="The walk-forward results"
          message={page.error}
          retry={page.reload}
        />
      ) : !data ? (
        <Loading label="Loading walk-forward results…" />
      ) : (
        <>
          <DataTable
            caption="Walk-forward results across experiments"
            columns={columns}
            rows={data.runs}
            rowKey={(row) => row.id}
            emptyTitle={
              mode === "nested"
                ? "No nested walk-forward results yet"
                : "No walk-forward results yet"
            }
            emptyBody="Turn on walk-forward (or nested walk-forward) in an experiment's validation settings and run it."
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
