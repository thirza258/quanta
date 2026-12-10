import { dataApi } from "@/features/data/api/client";
import { DataBadge } from "@/features/data/components/DataBadge";
import {
  DatasetPicker,
  NoDataset,
  useChosenDataset,
} from "@/features/data/components/DatasetPicker";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import { lineageView, type LineageNode } from "@/features/data/model/lineage";
import {
  formatInstant,
  kindLabel,
  shortHash,
} from "@/features/data/model/labels";
import { Loading } from "@/shared/components/ui";
import { Link } from "react-router-dom";

/** Where a dataset came from, what was made from it, and each version's steps. */
export default function Lineage() {
  const { catalog } = useDataLab();
  const dataset = useChosenDataset();
  const id = dataset?.id ?? "";
  const detail = useLoad(id ? () => dataApi.get(id) : null, `detail:${id}`);
  if (catalog && !dataset) return <NoDataset />;
  const view =
    detail.data && catalog ? lineageView(detail.data, catalog.datasets) : null;
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker />
      </div>
      {detail.error ? <div className="dl-error">{detail.error}</div> : null}
      {!view || !detail.data ? (
        <Loading label="Loading lineage…" />
      ) : (
        <>
          <div className="dl-lineage" role="group" aria-label="Lineage graph">
            <Column title="Sources and parents">
              {view.sources.map((source) => (
                <div key={source} className="dl-node">
                  <span className="dl-muted">source</span>
                  <strong className="dl-mono">{source}</strong>
                </div>
              ))}
              {view.upstream.map((node) => (
                <NodeCard key={node.id} node={node} />
              ))}
              {!view.sources.length && !view.upstream.length ? (
                <span className="dl-muted">No recorded source.</span>
              ) : null}
            </Column>
            <span className="dl-arrow" aria-hidden="true">
              →
            </span>
            <Column title="This dataset">
              <div className="dl-node focus">
                <span className="dl-muted">{kindLabel(detail.data.kind)}</span>
                <strong>{detail.data.name}</strong>
                <DataBadge item={detail.data} />
                <div className="dl-muted">
                  {detail.data.versions.length} version(s)
                </div>
              </div>
            </Column>
            <span className="dl-arrow" aria-hidden="true">
              →
            </span>
            <Column title="Derived datasets">
              {view.downstream.map((node) => (
                <NodeCard key={node.id} node={node} />
              ))}
              {!view.downstream.length ? (
                <span className="dl-muted">Nothing derived from it yet.</span>
              ) : null}
            </Column>
          </div>
          {[...view.versions].reverse().map((v) => (
            <section
              key={v.number}
              className="dl-panel"
              aria-label={`Version ${v.number} steps`}
            >
              <h3 className="dl-plain">
                Version {v.number} ·{" "}
                <span className="dl-hash">{shortHash(v.sha256, 16)}</span> ·{" "}
                {formatInstant(v.createdAt)}
                {v.adapter ? ` · adapter ${v.adapter}` : ""}
                {v.previous ? ` · follows v${v.previous}` : ""}
              </h3>
              <p className="dl-muted" style={{ marginTop: 0 }}>
                {v.source}
              </p>
              <ol className="dl-steps">
                {v.steps.map((step, index) => (
                  <li key={`${step.step}:${index}`}>
                    <strong>{step.title}</strong>
                    <div>
                      <span>{step.summary}</span>
                      <details>
                        <summary>Recorded fields</summary>
                        <pre>{JSON.stringify(step.raw, null, 2)}</pre>
                      </details>
                    </div>
                  </li>
                ))}
              </ol>
            </section>
          ))}
        </>
      )}
    </>
  );
}

function Column({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="dl-lineage-col">
      <span className="dl-muted">{title}</span>
      {children}
    </div>
  );
}

function NodeCard({ node }: { node: LineageNode }) {
  return (
    <div className={`dl-node${node.present ? "" : " missing"}`}>
      {node.present ? (
        <Link to={`/data-lab/lineage?dataset=${encodeURIComponent(node.id)}`}>
          <strong>{node.name}</strong>
        </Link>
      ) : (
        <strong title="Deleted, or not in your catalogue">
          {node.name} (not available)
        </strong>
      )}
      <span className="dl-muted">{node.detail}</span>
    </div>
  );
}
