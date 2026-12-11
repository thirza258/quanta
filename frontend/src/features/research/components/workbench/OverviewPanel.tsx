import { DataTable, type Column } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  DataBadge,
  LoadFailure,
  PanelHeading,
  RunStatusBadge,
  useRefreshWhile,
} from "@/features/research/components/workbench/ui";
import { formatTimestamp } from "@/features/research/model/experiment";
import { RUN_KIND } from "@/features/research/model/optimization";
import {
  runLink,
  workbenchApi,
  type HubOverview,
  type HubRun,
} from "@/features/research/model/workbench";
import { LabPanelGroup, ResetLayout } from "@/features/labs/layout/LabPanels";
import { useLabLayout } from "@/features/labs/layout/useLabLayout";
import { Loading } from "@/shared/components/ui";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

/** PRD §6.3's pages, and where each one is in the product. */
const PAGES = [
  ["Research Overview", "/workbench", "This tab: counts and recent runs."],
  ["Experiment Explorer", "/research", "Every registered experiment."],
  [
    "Experiment Configuration",
    "/research/new",
    "Register a hypothesis, data, strategy and validation.",
  ],
  [
    "Hyperparameter Optimization",
    "/workbench/studies",
    "Every study, with DSR and PBO.",
  ],
  [
    "Walk-Forward Validation",
    "/workbench/walk-forward",
    "Single and nested walk-forward results.",
  ],
  [
    "Experiment Comparison",
    "/workbench/comparisons",
    "Pick runs from any experiments and compare them.",
  ],
  ["Model Registry", "/models", "Registered models, versions and stages."],
  [
    "Artifact Explorer",
    "/research/artifacts",
    "Every output, with its SHA-256 and provenance.",
  ],
] as const;

/** The report is per run: link the newest completed run's, when there is one. */
function reportPage(recent: HubRun[] | undefined) {
  const run = recent?.find((item) => item.status === "completed");
  return [
    "Reproducibility Report",
    run ? `/research/runs/${encodeURIComponent(run.id)}/report` : null,
    run
      ? `Of ${RUN_KIND[run.kind] ?? run.kind} #${run.number}; every completed run has one.`
      : "One per completed run; none has completed yet.",
  ] as const;
}

const recentColumns: Column<HubRun>[] = [
  {
    key: "run",
    header: "Run",
    cell: (run) => `${RUN_KIND[run.kind] ?? run.kind} #${run.number}`,
  },
  {
    key: "experiment",
    header: "Experiment",
    cell: (run) => (
      <Link to={`/research/${encodeURIComponent(run.experiment.id)}`}>
        #{run.experiment.number} {run.experiment.title}
      </Link>
    ),
  },
  {
    key: "status",
    header: "Status",
    cell: (run) => <RunStatusBadge status={run.status} />,
  },
  {
    key: "data",
    header: "Data",
    cell: (run) => <DataBadge dataset={run.dataset} />,
    secondary: true,
  },
  {
    key: "when",
    header: "Started",
    cell: (run) => formatTimestamp(run.created_at),
    secondary: true,
  },
  {
    key: "open",
    header: "Open",
    cell: (run) => {
      const link = runLink(run);
      return (
        <Link className="wb-row-link" to={link.to}>
          {link.label}
        </Link>
      );
    },
  },
];

function Kpis({ counts }: { counts: HubOverview["counts"] }) {
  const tiles: [string, number, string, string | null][] = [
    ["Experiments", counts.experiments, "/research", null],
    [
      "Runs",
      counts.runs,
      "/workbench/comparisons",
      "With reruns and reproductions",
    ],
    ["Studies", counts.studies, "/workbench/studies", "Hyperparameter studies"],
    [
      "Walk-forward results",
      counts.walk_forward,
      "/workbench/walk-forward",
      `${counts.nested} nested`,
    ],
    ["Models", counts.models, "/workbench/models", null],
    ["Artifacts", counts.artifacts, "/workbench/artifacts", null],
  ];
  return (
    <ul className="wb-kpis" aria-label="Counts across your experiments">
      {tiles.map(([label, value, to, hint]) => (
        <li key={label}>
          <Link className="wb-kpi" to={to}>
            <span className="wb-kpi-label">{label}</span>
            <strong className="num">{value}</strong>
            {hint ? <small>{hint}</small> : null}
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Research Overview (PRD §6.3): counts and the newest runs across experiments. */
export default function OverviewPanel() {
  const overview = useLoad(() => workbenchApi.overview(), "overview");
  const layout = useLabLayout("workbench.overview");
  const data = overview.data;
  useRefreshWhile(!!data && data.counts.active > 0, overview.reload);
  return (
    <section className="wb-panel" aria-labelledby="wb-overview-title">
      <PanelHeading
        id="wb-overview"
        title="Research Overview"
        action={layout.customised ? <ResetLayout layout={layout} /> : undefined}
      >
        Everything you have registered, across every experiment.
        {data?.counts.active
          ? ` ${data.counts.active} ${data.counts.active === 1 ? "run is" : "runs are"} queued or running.`
          : ""}
      </PanelHeading>
      {overview.error && !data ? (
        <LoadFailure
          what="The overview"
          message={overview.error}
          retry={overview.reload}
        />
      ) : !data ? (
        <Loading label="Counting your research…" />
      ) : null}
      <LabPanelGroup
        group="overview"
        layout={layout}
        panels={[
          {
            id: "counts",
            title: "Counts",
            content: data ? <Kpis counts={data.counts} /> : null,
          },
          {
            id: "recent",
            title: "Recent activity",
            content: data ? (
              <DataTable
                caption="The newest runs across your experiments"
                columns={recentColumns}
                rows={data.recent}
                rowKey={(run) => run.id}
                emptyTitle="No runs yet"
                emptyBody="Register an experiment in the Research Registry and run it; its runs, studies and reproductions appear here."
              />
            ) : null,
          },
          {
            id: "pages",
            title: "Research pages",
            content: (
              <ul className="wb-pages">
                {[...PAGES, reportPage(data?.recent)].map(
                  ([title, to, note]) => (
                    <li key={title}>
                      {to ? (
                        <Link to={to}>
                          {title}
                          <ArrowUpRight size={14} aria-hidden="true" />
                        </Link>
                      ) : (
                        <strong>{title}</strong>
                      )}
                      <span>{note}</span>
                    </li>
                  ),
                )}
              </ul>
            ),
          },
        ]}
      />
    </section>
  );
}
