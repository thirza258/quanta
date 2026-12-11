import { DataTable, type Column } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  LoadFailure,
  PanelHeading,
} from "@/features/research/components/workbench/ui";
import {
  formatBytes,
  type ArtifactSummary,
} from "@/features/research/model/artifacts";
import { formatTimestamp } from "@/features/research/model/experiment";
import { workbenchApi } from "@/features/research/model/workbench";
import { Loading } from "@/shared/components/ui";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

const NEWEST = 5;

const explorer = (query = "") => `/research/artifacts${query}`;

const columns: Column<ArtifactSummary>[] = [
  {
    key: "artifact",
    header: "Artifact",
    cell: (a) => (
      <Link to={explorer(`?artifact=${encodeURIComponent(a.id)}`)}>
        {a.label}
      </Link>
    ),
  },
  {
    key: "sha",
    header: "SHA-256",
    cell: (a) => <code className="wb-hash">{a.sha256.slice(0, 12)}…</code>,
    secondary: true,
  },
  {
    key: "size",
    header: "Size",
    cell: (a) => formatBytes(a.size),
    align: "right",
    secondary: true,
  },
  {
    key: "kept",
    header: "Bytes",
    cell: (a) => (a.downloadable ? "Kept" : "Receipt only"),
  },
  {
    key: "created",
    header: "Created",
    cell: (a) => formatTimestamp(a.created_at),
  },
];

/** Artifact Explorer (PRD §6.3), summarised; the explorer does the rest. */
export default function ArtifactsPanel() {
  const list = useLoad(() => workbenchApi.artifacts(NEWEST), "artifacts");
  const data = list.data;
  return (
    <section className="wb-panel" aria-labelledby="wb-artifacts-title">
      <PanelHeading
        id="wb-artifacts"
        title="Artifact Explorer"
        action={
          <Link className="button secondary small" to={explorer()}>
            Open Artifact Explorer
            <ArrowUpRight size={15} aria-hidden="true" />
          </Link>
        }
      >
        Every output your research produced: run results, research notes,
        validation reports, risk reports, market simulations and deletion
        records, each with its SHA-256 and provenance. Kept bytes are digested
        again on every download.
      </PanelHeading>
      {list.error && !data ? (
        <LoadFailure
          what="The artifacts"
          message={list.error}
          retry={list.reload}
        />
      ) : !data ? (
        <Loading label="Listing artifacts…" />
      ) : (
        <>
          <ul className="wb-kinds" aria-label="Artifacts by kind">
            {data.kinds.map((kind) => (
              <li key={kind.kind}>
                <Link to={explorer(`?kind=${kind.kind}`)}>
                  {kind.label}
                  <strong className="num">{kind.count}</strong>
                </Link>
              </li>
            ))}
          </ul>
          <div className="wb-block">
            <h3>Newest artifacts</h3>
            <p className="muted wb-summary" role="status">
              {data.total === 1 ? "1 artifact" : `${data.total} artifacts`} in
              all
              {data.total > data.artifacts.length
                ? `; the ${data.artifacts.length} newest are below`
                : ""}
              .
            </p>
            <DataTable
              caption="The newest artifacts"
              columns={columns}
              rows={data.artifacts}
              rowKey={(a) => a.id}
              emptyTitle="No artifacts yet"
              emptyBody="A completed run stores its results as an artifact; exported notes, model reports, risk reports and simulations follow."
            />
          </div>
        </>
      )}
    </section>
  );
}
