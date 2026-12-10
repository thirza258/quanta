import "@/features/research/experiment-detail.css";
import { SectionHeading } from "@/features/research/components/experiment/ui";
import {
  formatTimestamp,
  shortHash,
} from "@/features/research/model/experiment";
import {
  formatComparison,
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
  const runs = useMemo(() => parseIds(params.get("runs")), [params]);
  const experiments = useMemo(
    () => parseIds(params.get("experiments")),
    [params],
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
          title={`Choose 2 to ${MAX_COMPARE} experiments to compare.`}
          description="Select experiments in the research registry, or open a study and compare it with the experiment's current run."
        >
          {back}
        </EmptyState>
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
  const { items, scopes } = comparison;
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
                items={items}
                cell={(i) =>
                  `${i.strategy.name} v${i.strategy.version} · ${shortHash(i.strategy.sha256)}`
                }
              />
              <Row
                label="Dataset version"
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

      {comparison.categories.map((category) => (
        <section
          key={category.id}
          className="xd-section"
          aria-labelledby={`${category.id}-title`}
        >
          <SectionHeading
            id={category.id}
            eyebrow={category.label.toUpperCase()}
            title={category.label}
          />
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">{category.label}</caption>
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  {items.map((item) =>
                    category.scoped ? (
                      scopes.map((scope) => (
                        <th
                          scope="col"
                          key={`${item.run_id}-${scope.id}`}
                          className={`num${scope.sample === "in" ? " is-sample-in" : ""}`}
                        >
                          {name(item)}
                          <small>{scope.label}</small>
                        </th>
                      ))
                    ) : (
                      <th scope="col" key={item.run_id} className="num">
                        {name(item)}
                        <small>{runLabel(item)}</small>
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {category.metrics.map((metric) => (
                  <tr key={metric.id}>
                    <th scope="row">{metric.label}</th>
                    {metric.values.map((values, index) =>
                      category.scoped ? (
                        scopes.map((scope) => (
                          <td
                            key={`${index}-${scope.id}`}
                            className={`num${scope.sample === "in" ? " is-sample-in" : ""}`}
                          >
                            {formatComparison(values[scope.id], metric.unit)}
                          </td>
                        ))
                      ) : (
                        <td key={index} className="num">
                          {formatComparison(values.run, metric.unit)}
                        </td>
                      ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {category.scoped ? (
            <p className="xd-hint">
              Shaded columns are in sample: the data the configuration was
              chosen on. A study has no full-history or walk-forward figures.
            </p>
          ) : null}
        </section>
      ))}

      {comparison.unavailable.length ? (
        <section className="xd-section" aria-labelledby="unavailable-title">
          <SectionHeading
            id="unavailable"
            eyebrow="NOT MEASURED YET"
            title="What this comparison cannot show"
          />
          <ul className="xd-hint">
            {comparison.unavailable.map((gap) => (
              <li key={gap.category}>
                <strong>{gap.metrics.join(", ")}</strong>: {gap.reason}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function Row({
  label,
  items,
  cell,
}: {
  label: string;
  items: ComparisonItem[];
  cell: (item: ComparisonItem) => string;
}) {
  return (
    <tr>
      <th scope="row">{label}</th>
      {items.map((item) => (
        <td key={item.run_id} className="xd-mono-line">
          {cell(item)}
        </td>
      ))}
    </tr>
  );
}
