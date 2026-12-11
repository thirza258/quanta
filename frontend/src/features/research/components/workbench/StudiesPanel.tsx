import { DataTable, type Column } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  DataBadge,
  LoadFailure,
  PanelHeading,
  Pager,
  RunStatusBadge,
  usePageOffset,
  useRefreshWhile,
} from "@/features/research/components/workbench/ui";
import { formatMetric } from "@/features/research/model/experiment";
import { isActive } from "@/features/research/model/registry";
import {
  acquisitionLabel,
  algorithmLabel,
  formatStudyBest,
  objectivesLabel,
  PAGE_SIZE,
  runLink,
  studyTrials,
  workbenchApi,
  type HubStudy,
} from "@/features/research/model/workbench";
import { Loading } from "@/shared/components/ui";
import { Link } from "react-router-dom";

const ratio = (value: number | null | undefined) =>
  formatMetric(value, "ratio");
const share = (value: number | null | undefined) =>
  formatMetric(value, "percent");

const columns: Column<HubStudy>[] = [
  {
    key: "study",
    header: "Study",
    cell: (row) => {
      const link = runLink(row);
      return (
        <Link
          to={link.to}
          aria-label={`${link.label} #${row.number} of ${row.experiment.title}`}
        >
          Study #{row.number}
        </Link>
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
    key: "algorithm",
    header: "Algorithm",
    cell: (row) => {
      const acquisition = acquisitionLabel(row.study);
      return acquisition ? (
        <span className="wb-stack">
          <span>{algorithmLabel(row.study.algorithm)}</span>
          <small>{acquisition}</small>
        </span>
      ) : (
        algorithmLabel(row.study.algorithm)
      );
    },
    value: (row) => algorithmLabel(row.study.algorithm),
  },
  {
    key: "objective",
    header: "Objective",
    cell: (row) => objectivesLabel(row.study),
    value: (row) => objectivesLabel(row.study),
  },
  {
    key: "status",
    header: "Status",
    cell: (row) => <RunStatusBadge status={row.status} />,
    value: (row) => row.status,
  },
  {
    key: "trials",
    header: "Trials",
    cell: (row) => studyTrials(row),
    value: (row) => row.study.trials?.total ?? row.progress.done,
    secondary: true,
  },
  {
    key: "best",
    header: "Best value (in-sample)",
    cell: (row) => formatStudyBest(row.study),
    value: (row) => row.study.best?.value,
    align: "right",
  },
  {
    key: "oos",
    header: "Best trial OOS Sharpe",
    cell: (row) => ratio(row.study.best?.out_of_sample_sharpe),
    value: (row) => row.study.best?.out_of_sample_sharpe,
    align: "right",
  },
  {
    key: "dsr",
    header: "DSR",
    cell: (row) => (
      <span title={row.study.diagnostics?.deflated_sharpe ?? undefined}>
        {share(row.study.deflated_sharpe)}
      </span>
    ),
    value: (row) => row.study.deflated_sharpe,
    align: "right",
  },
  {
    key: "pbo",
    header: "PBO",
    cell: (row) => (
      <span title={row.study.diagnostics?.pbo ?? undefined}>
        {share(row.study.pbo)}
      </span>
    ),
    value: (row) => row.study.pbo,
    align: "right",
  },
  {
    key: "data",
    header: "Data",
    cell: (row) => <DataBadge dataset={row.dataset} />,
    value: (row) => (row.dataset.synthetic ? 1 : 0),
    secondary: true,
  },
];

/** Hyperparameter Optimization (PRD §6.3): every study across experiments. */
export default function StudiesPanel() {
  const [offset, setOffset] = usePageOffset();
  const page = useLoad(
    () => workbenchApi.studies({ offset, limit: PAGE_SIZE }),
    `studies:${offset}`,
  );
  const data = page.data;
  useRefreshWhile(!!data?.studies.some(isActive), page.reload);
  return (
    <section className="wb-panel" aria-labelledby="wb-studies-title">
      <PanelHeading id="wb-studies" title="Hyperparameter Optimization">
        Every study across your experiments, newest first. A study selects on
        its validation window, so its best value is in-sample to the search; the
        best trial is then run once on a test window it never saw
        (out-of-sample, OOS). DSR is the deflated Sharpe ratio of the best trial
        and PBO the probability of backtest overfitting, both over the study's
        own trials on the selection window.
      </PanelHeading>
      {page.error && !data ? (
        <LoadFailure
          what="The studies"
          message={page.error}
          retry={page.reload}
        />
      ) : !data ? (
        <Loading label="Loading studies…" />
      ) : (
        <>
          <DataTable
            caption="Hyperparameter studies across experiments"
            columns={columns}
            rows={data.studies}
            rowKey={(row) => row.id}
            emptyTitle="No studies yet"
            emptyBody="Open an experiment in the Research Registry and start a study in its Optimization section."
          />
          <Pager
            total={data.total}
            offset={data.offset}
            limit={data.limit}
            noun="studies"
            onOffset={setOffset}
          />
        </>
      )}
    </section>
  );
}
