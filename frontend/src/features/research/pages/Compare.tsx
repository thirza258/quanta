import "@/features/research/experiment-detail.css";
import "@/features/research/research-registry.css";
import "@/features/research/workbench.css";
import {
  Notice,
  SectionHeading,
} from "@/features/research/components/experiment/ui";
import { ComparisonTables } from "@/features/research/components/registry/ComparisonTables";
import ComparisonsPanel from "@/features/research/components/workbench/ComparisonsPanel";
import { versionDifferences } from "@/features/research/model/comparison";
import {
  formatTimestamp,
  shortHash,
} from "@/features/research/model/experiment";
import {
  formatTrialParams,
  MAX_COMPARE,
  parseIds,
  RUN_KIND,
} from "@/features/research/model/optimization";
import type {
  Comparison,
  ComparisonItem,
} from "@/features/research/model/registry";
import { researchApi } from "@/features/research/model/registry";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import { Scale, TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

type Load =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; comparison: Comparison };

const name = (item: ComparisonItem) =>
  `#${item.experiment.number} ${item.experiment.title}`;

const runLabel = (item: ComparisonItem) =>
  `${RUN_KIND[item.kind]} #${item.run_number}`;

/** Two or more completed runs side by side (labs M7). */
export default function Compare() {
  const [params] = useSearchParams();
  // Keyed by the ids, not the whole query: paging the run picker below changes
  // the query without changing what is compared.
  const runsParam = params.get("runs");
  const experimentsParam = params.get("experiments");
  const runs = useMemo(() => parseIds(runsParam), [runsParam]);
  const experiments = useMemo(
    () => parseIds(experimentsParam),
    [experimentsParam],
  );
  const count = runs.length + experiments.length;
  const [state, setState] = useState<Load>({ status: "loading" });

  useEffect(() => {
    if (count < 2 || count > MAX_COMPARE) return;
    let cancelled = false;
    setState({ status: "loading" });
    researchApi
      .compare({ runs, experiments })
      .then((comparison) => {
        if (!cancelled) setState({ status: "ready", comparison });
      })
      .catch((e) => {
        if (!cancelled)
          setState({
            status: "error",
            message:
              e instanceof ApiError
                ? e.message
                : "The comparison could not be loaded.",
          });
      });
    return () => {
      cancelled = true;
    };
  }, [runs, experiments, count]);

  const back = (
    <Link className="button secondary" to="/research">
      Research registry
    </Link>
  );
  if (count < 2 || count > MAX_COMPARE)
    return (
      <div className="page xd">
        <EmptyState
          icon={<Scale size={28} />}
          title={`Choose 2 to ${MAX_COMPARE} runs to compare.`}
          description="Pick any completed runs below, from any experiments, on any dataset or strategy version. You can also select experiments in the research registry."
        >
          {back}
        </EmptyState>
        <ComparisonsPanel title="Choose runs to compare" />
      </div>
    );
  if (state.status === "loading")
    return (
      <div className="page xd">
        <Loading label="Comparing…" />
      </div>
    );
  if (state.status === "error")
    return (
      <div className="page xd">
        <EmptyState
          icon={<TriangleAlert size={28} />}
          title="The comparison could not be made."
          description={state.message}
        >
          {back}
        </EmptyState>
      </div>
    );

  const { comparison } = state;
  const { items } = comparison;
  const versions = versionDifferences(items);
  const differs = versions.strategy.differs || versions.dataset.differs;
  return (
    <div className="page xd xd-compare">
      <div className="page-eyebrow">
        <span className="green-dot" />
        COMPARE EXPERIMENTS
      </div>
      <h1>{items.length} runs side by side</h1>
      <p className="page-subtitle">
        Every number below is read from the runs' stored results. In-sample
        figures come from the data the configuration was selected on;
        out-of-sample figures come from data it never saw.
      </p>
      <Notice
        tone={differs ? "warn" : "info"}
        title={
          differs
            ? "These runs used different versions"
            : "Same strategy and dataset versions"
        }
      >
        {versions.summary.join(" ")}
      </Notice>

      <section className="xd-section" aria-labelledby="versions-title">
        <SectionHeading
          id="versions"
          eyebrow="WHAT IS COMPARED"
          title="Versions and settings"
        />
        <div className="table-scroll xd-table xd-table-full">
          <table>
            <caption className="sr-only">Compared runs</caption>
            <thead>
              <tr>
                <th scope="col">Input</th>
                {items.map((item) => (
                  <th scope="col" key={item.run_id}>
                    <Link to={`/research/${item.experiment.id}`}>
                      {name(item)}
                    </Link>
                    <small>{runLabel(item)}</small>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <Row
                label="Finished"
                items={items}
                cell={(i) => formatTimestamp(i.finished_at)}
              />
              <Row
                label="Forked from"
                items={items}
                cell={(i) =>
                  i.parent ? `#${i.parent.number} ${i.parent.title}` : "—"
                }
              />
              <Row
                label="Strategy version"
                differs={versions.strategy.differs}
                items={items}
                cell={(i) =>
                  `${i.strategy.name} v${i.strategy.version} · ${shortHash(i.strategy.sha256)}`
                }
              />
              <Row
                label="Dataset version"
                differs={versions.dataset.differs}
                items={items}
                cell={(i) =>
                  `${i.dataset.label ?? i.dataset.key ?? "—"}${i.dataset.version != null ? ` v${i.dataset.version}` : ""}`
                }
              />
              <Row
                label="Configuration"
                items={items}
                cell={(i) =>
                  i.config_sha256 ? shortHash(i.config_sha256) : "—"
                }
              />
              <Row
                label="Parameters"
                items={items}
                cell={(i) =>
                  i.study
                    ? `best of study: ${formatTrialParams(i.study.best_params ?? {}, [])}`
                    : `base: ${formatTrialParams(i.parameters, [])}`
                }
              />
              <Row
                label="Study"
                items={items}
                cell={(i) =>
                  i.study
                    ? `${i.study.algorithm}, ${i.study.objective}, seed ${i.study.seed}`
                    : "—"
                }
              />
            </tbody>
          </table>
        </div>
      </section>

      <ComparisonTables
        comparison={comparison}
        column={(index) => ({
          name: name(items[index]),
          detail: runLabel(items[index]),
        })}
      />

      <details className="xd-section xd-compare-picker">
        <summary>Change the runs compared</summary>
        <ComparisonsPanel
          key={items.map((item) => item.run_id).join(",")}
          title="Choose runs to compare"
          initial={items.map((item) => ({
            id: item.run_id,
            name: `${runLabel(item)} of ${name(item)}`,
          }))}
        />
      </details>
    </div>
  );
}

function Row({
  label,
  items,
  cell,
  differs = false,
}: {
  label: string;
  items: ComparisonItem[];
  cell: (item: ComparisonItem) => string;
  differs?: boolean;
}) {
  return (
    <tr className={differs ? "is-different" : undefined}>
      <th scope="row">
        {label}
        {differs ? <small>differs</small> : null}
      </th>
      {items.map((item) => (
        <td key={item.run_id} className="xd-mono-line">
          {cell(item)}
        </td>
      ))}
    </tr>
  );
}
