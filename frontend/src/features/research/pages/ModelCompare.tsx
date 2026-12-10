import "@/features/research/experiment-detail.css";
import "@/features/research/model-registry.css";
import { SectionHeading } from "@/features/research/components/experiment/ui";
import { StageBadge } from "@/features/research/components/models/StageBadge";
import { ComparisonTables } from "@/features/research/components/registry/ComparisonTables";
import { shortHash } from "@/features/research/model/experiment";
import {
  evidenceLine,
  MAX_COMPARE_VERSIONS,
  modelApi,
  parseVersions,
  SELECTION,
  type ModelComparison,
  type ModelVersion,
} from "@/features/research/model/modelRegistry";
import { formatTrialParams } from "@/features/research/model/optimization";
import { ApiError } from "@/shared/api/client";
import { EmptyState, Loading } from "@/shared/components/ui";
import { Scale, TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

type Load =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; comparison: ModelComparison };

/** Versions of one model side by side, through the run comparison (labs M8). */
export default function ModelCompare() {
  const { modelId = "" } = useParams();
  const [params] = useSearchParams();
  const versions = useMemo(
    () => parseVersions(params.get("versions")),
    [params],
  );
  const valid = versions.length >= 2 && versions.length <= MAX_COMPARE_VERSIONS;
  const [state, setState] = useState<Load>({ status: "loading" });

  useEffect(() => {
    if (!valid) return;
    let cancelled = false;
    setState({ status: "loading" });
    modelApi
      .compare(modelId, versions)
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
  }, [modelId, versions, valid]);

  const back = (
    <Link className="button secondary" to={`/models/${modelId}`}>
      Back to the model
    </Link>
  );
  if (!valid)
    return (
      <div className="page xd">
        <EmptyState
          icon={<Scale size={28} />}
          title={`Choose 2 to ${MAX_COMPARE_VERSIONS} versions to compare.`}
          description="Tick the versions on the model's page, then choose Compare."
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
  const shown = comparison.versions;
  return (
    <div className="page xd xd-compare">
      <div className="page-eyebrow">
        <span className="green-dot" />
        COMPARE VERSIONS
      </div>
      <h1>
        <Link to={`/models/${comparison.model.id}`}>
          {comparison.model.name}
        </Link>
        : {shown.length} versions side by side
      </h1>
      <p className="page-subtitle">
        Each column is the configuration a version registered, read from its
        training run's stored results. A study trial other than the best was
        never run on the test window, so it has no out-of-sample figures.
      </p>

      <section className="xd-section" aria-labelledby="versions-title">
        <SectionHeading
          id="versions"
          eyebrow="WHAT IS COMPARED"
          title="Versions and lineage"
        />
        <div className="table-scroll xd-table xd-table-full">
          <table>
            <caption className="sr-only">Compared versions</caption>
            <thead>
              <tr>
                <th scope="col">Input</th>
                {shown.map((v) => (
                  <th scope="col" key={v.id}>
                    Version {v.version}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <Row
                label="Stage"
                versions={shown}
                cell={(v) => <StageBadge stage={v.stage} />}
              />
              <Row
                label="Configuration"
                versions={shown}
                cell={(v) =>
                  `${SELECTION[v.selection]}${v.trial ? ` #${v.trial.number}` : ""}: ${formatTrialParams(v.parameters, [])}`
                }
              />
              <Row
                label="Training run"
                versions={shown}
                cell={(v) => (
                  <Link to={`/research/${v.experiment.id}`}>
                    #{v.experiment.number} {v.experiment.title} ·{" "}
                    {v.run.kind === "study" ? "study" : "run"} #{v.run.number}
                  </Link>
                )}
              />
              <Row
                label="Dataset version"
                versions={shown}
                cell={(v) =>
                  `${v.dataset.label ?? v.dataset.key} v${v.dataset.version}${v.synthetic ? " (synthetic)" : ""}`
                }
              />
              <Row
                label="Strategy version"
                versions={shown}
                cell={(v) =>
                  `${v.strategy.name} v${v.strategy.version} · ${shortHash(v.strategy.sha256)}`
                }
              />
              <Row
                label="Validation report"
                versions={shown}
                cell={(v) =>
                  `${evidenceLine(v.evaluation)}${v.evaluation.out_of_sample ? ` (${v.evaluation.out_of_sample.label})` : ""}`
                }
              />
            </tbody>
          </table>
        </div>
      </section>

      <ComparisonTables
        comparison={comparison}
        column={(index) => ({
          name: `v${shown[index].version}`,
          detail: SELECTION[shown[index].selection],
        })}
      />
    </div>
  );
}

function Row({
  label,
  versions,
  cell,
}: {
  label: string;
  versions: ModelVersion[];
  cell: (version: ModelVersion) => ReactNode;
}) {
  return (
    <tr>
      <th scope="row">{label}</th>
      {versions.map((v) => (
        <td key={v.id} className="xd-mono-line">
          {cell(v)}
        </td>
      ))}
    </tr>
  );
}
