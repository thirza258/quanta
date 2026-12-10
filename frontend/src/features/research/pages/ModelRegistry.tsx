import {
  StageBadge,
  SyntheticBadge,
} from "@/features/research/components/models/StageBadge";
import { formatTimestamp } from "@/features/research/model/experiment";
import {
  modelApi,
  type ModelList,
} from "@/features/research/model/modelRegistry";
import "@/features/research/model-registry.css";
import "@/features/research/research-registry.css";
import { EmptyState, Loading } from "@/shared/components/ui";
import { Boxes, CloudOff, Info, Microscope, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

/** Every registered model of the owner (labs M8). */
export default function ModelRegistry() {
  const [list, setList] = useState<ModelList | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    modelApi
      .list()
      .then((next) => {
        if (!cancelled) {
          setList(next);
          setError("");
        }
      })
      .catch((e) => {
        if (!cancelled) setError((e as Error).message);
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  return (
    <div className="page registry-page">
      <div className="page-eyebrow">
        <span className="green-dot" />
        MODEL REGISTRY
      </div>
      <div className="page-title-row">
        <div>
          <h1>Versioned models, and the evidence that promoted them.</h1>
          <p className="page-subtitle">
            A model version is a fixed configuration of an experiment's
            strategy, registered from the run that trained it. Each version
            keeps its run, dataset version, environment and a validation report,
            and every change of stage is recorded.
          </p>
        </div>
      </div>
      <p className="registry-note" role="note">
        <Info size={15} aria-hidden="true" />
        Staging and Production-ready are labels only. Quanta runs research and
        simulations: there is no live deployment, broker connection or
        real-money trading.
      </p>
      {list === null ? (
        error ? (
          <div role="alert">
            <EmptyState
              icon={<CloudOff size={28} />}
              title="The model registry is unavailable."
              description={error}
            >
              <button
                type="button"
                className="button secondary"
                onClick={() => setAttempt((n) => n + 1)}
              >
                <RotateCcw size={15} />
                Try again
              </button>
            </EmptyState>
          </div>
        ) : (
          <Loading label="Opening the model registry…" />
        )
      ) : list.models.length ? (
        <section aria-label="Registered models">
          <div className="catalog-toolbar registry-toolbar">
            <span className="muted" role="status">
              {list.models.length} of {list.limits.models} models · approval
              needs {list.limits.min_oos_bars} out-of-sample bars
            </span>
          </div>
          <div className="registry-list">
            {list.models.map((m) => (
              <article key={m.id} className="registry-card">
                <div className="registry-card-head">
                  <span className="registry-card-number mono">
                    {m.latest ? `v${m.latest.version}` : "—"}
                  </span>
                  <h2 className="registry-card-title">
                    <Link to={`/models/${m.id}`}>{m.name}</Link>
                  </h2>
                </div>
                <div className="registry-card-badges">
                  {m.latest ? <StageBadge stage={m.latest.stage} /> : null}
                  {m.synthetic ? <SyntheticBadge /> : null}
                </div>
                {m.description ? (
                  <p className="registry-card-meta">{m.description}</p>
                ) : null}
                <dl className="registry-card-metrics">
                  <div>
                    <dt>Versions</dt>
                    <dd>{m.versions}</dd>
                  </div>
                  <div>
                    <dt>Staging</dt>
                    <dd>
                      {m.holders.staging != null
                        ? `v${m.holders.staging}`
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>Production-ready</dt>
                    <dd>
                      {m.holders.production_ready != null
                        ? `v${m.holders.production_ready}`
                        : "—"}
                    </dd>
                  </div>
                </dl>
                <p className="registry-card-updated">
                  Registered {formatTimestamp(m.created_at)}
                </p>
              </article>
            ))}
          </div>
        </section>
      ) : (
        <EmptyState
          icon={<Boxes size={28} />}
          title="No model registered yet."
          description="Open an experiment with a completed run, or a finished study, and choose Register as a model version. The run, its dataset version and a validation report come with it."
        >
          <Link className="button primary" to="/research">
            <Microscope size={16} />
            Experiment registry
          </Link>
        </EmptyState>
      )}
    </div>
  );
}
