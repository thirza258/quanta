import { DataTable, type Column } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  StageBadge,
  SyntheticBadge,
} from "@/features/research/components/models/StageBadge";
import {
  LoadFailure,
  PanelHeading,
} from "@/features/research/components/workbench/ui";
import { formatTimestamp } from "@/features/research/model/experiment";
import {
  modelApi,
  STAGE,
  type ModelSummary,
} from "@/features/research/model/modelRegistry";
import { Loading } from "@/shared/components/ui";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

const holder = (version: number | null) =>
  version != null ? `v${version}` : "—";

const columns: Column<ModelSummary>[] = [
  {
    key: "name",
    header: "Model",
    cell: (m) => (
      <Link to={`/models/${encodeURIComponent(m.id)}`}>{m.name}</Link>
    ),
    value: (m) => m.name,
  },
  {
    key: "versions",
    header: "Versions",
    cell: (m) => String(m.versions),
    value: (m) => m.versions,
    align: "right",
  },
  {
    key: "latest",
    header: "Latest version",
    cell: (m) =>
      m.latest ? (
        <span className="wb-inline">
          v{m.latest.version} <StageBadge stage={m.latest.stage} />
        </span>
      ) : (
        "—"
      ),
    value: (m) => (m.latest ? STAGE[m.latest.stage].label : null),
  },
  {
    key: "staging",
    header: "Staging",
    cell: (m) => holder(m.holders.staging),
    value: (m) => m.holders.staging,
    align: "right",
    secondary: true,
  },
  {
    key: "production",
    header: "Production-ready",
    cell: (m) => holder(m.holders.production_ready),
    value: (m) => m.holders.production_ready,
    align: "right",
    secondary: true,
  },
  {
    key: "data",
    header: "Data",
    cell: (m) =>
      m.synthetic ? (
        <SyntheticBadge />
      ) : (
        <span className="registry-badge tone-neutral">Historical data</span>
      ),
    value: (m) => (m.synthetic ? 1 : 0),
  },
  {
    key: "registered",
    header: "Registered",
    cell: (m) => formatTimestamp(m.created_at),
    value: (m) => m.created_at,
    secondary: true,
  },
];

/** Model Registry (PRD §6.3), summarised; the registry page does the rest. */
export default function ModelsPanel() {
  const list = useLoad(() => modelApi.list(), "models");
  const data = list.data;
  const staged = data?.models.filter((m) => m.holders.staging != null).length;
  const ready = data?.models.filter(
    (m) => m.holders.production_ready != null,
  ).length;
  return (
    <section className="wb-panel" aria-labelledby="wb-models-title">
      <PanelHeading
        id="wb-models"
        title="Model Registry"
        action={
          <Link className="button secondary small" to="/models">
            Open Model Registry
            <ArrowUpRight size={15} aria-hidden="true" />
          </Link>
        }
      >
        Models registered from completed runs and study trials, with their
        latest version and stage. A model trained on generated data is marked
        synthetic: its figures are simulated. Production-ready is a label;
        Quanta deploys nothing.
      </PanelHeading>
      {list.error && !data ? (
        <LoadFailure
          what="The model registry"
          message={list.error}
          retry={list.reload}
        />
      ) : !data ? (
        <Loading label="Opening the model registry…" />
      ) : (
        <>
          <p className="muted wb-summary" role="status">
            {data.models.length} of {data.limits.models} models · {staged} in
            Staging · {ready} Production-ready
          </p>
          <DataTable
            caption="Registered models"
            columns={columns}
            rows={data.models}
            rowKey={(m) => m.id}
            emptyTitle="No model registered yet"
            emptyBody="Open an experiment with a completed run, or a finished study, and choose Register as a model version."
          />
        </>
      )}
    </section>
  );
}
