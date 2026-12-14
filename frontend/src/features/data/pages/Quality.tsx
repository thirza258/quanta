import { Button, Metric, StatusBadge } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { DataBadge } from "@/features/data/components/DataBadge";
import { DriftPanel } from "@/features/data/components/DriftPanel";
import { QualityConfigPanel } from "@/features/data/components/QualityConfigPanel";
import {
  DatasetPicker,
  NoDataset,
  useChosenDataset,
} from "@/features/data/components/DatasetPicker";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  formatInstant,
  qualitySymbol,
  qualityTone,
  shortHash,
} from "@/features/data/model/labels";
import { validationLines } from "@/features/data/model/events";
import { Loading } from "@/shared/components/ui";
import { Play } from "lucide-react";
import { useState } from "react";

/** The quality rules' results for a dataset, newest first, a re-run, the saved rule
 * configuration and the drift view. */
export default function Quality() {
  const { catalog, reloadCatalog } = useDataLab();
  const dataset = useChosenDataset(["security_store"]);
  const id = dataset?.id ?? "";
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [chosen, setChosen] = useState("");
  const results = useLoad(
    id ? () => dataApi.quality(id) : null,
    `quality:${id}:${refresh}`,
  );

  const others = (catalog?.datasets ?? []).filter(
    (d) => d.kind === "security_store" && d.id !== id,
  );
  const [reference, setReference] = useState("");
  const [tolerance, setTolerance] = useState(5);
  const against = others.find((d) => d.id === reference) ?? others[0] ?? null;

  async function reconcileNow() {
    if (!against) return;
    setBusy(true);
    setError("");
    try {
      const result = await dataApi.reconcile(id, {
        reference_dataset_id: against.id,
        params: { price_tolerance_bps: tolerance },
      });
      setChosen(result.id);
      setRefresh((n) => n + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function rerun() {
    setBusy(true);
    setError("");
    try {
      const result = await dataApi.runQuality(id);
      setChosen(result.id);
      setRefresh((n) => n + 1);
      reloadCatalog();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (catalog && !dataset) return <NoDataset />;
  const list = [...(results.data?.results ?? [])].reverse();
  const result = list.find((r) => r.id === chosen) ?? list[0] ?? null;
  const failed = result?.rules.filter((r) => r.status === "fail").length ?? 0;
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker kinds={["security_store"]} />
        <label>
          Result
          <select
            value={result?.id ?? ""}
            onChange={(e) => setChosen(e.target.value)}
          >
            {list.map((r) => (
              <option key={r.id} value={r.id}>
                {formatInstant(r.created_at)} · {r.trigger} · {r.status}
              </option>
            ))}
          </select>
        </label>
        <Button
          size="sm"
          tone="primary"
          icon={<Play size={14} />}
          disabled={busy || !id}
          onClick={() => void rerun()}
        >
          Run the rules now
        </Button>
      </div>
      <form
        className="dl-toolbar"
        aria-label="Reconcile with another source"
        onSubmit={(e) => {
          e.preventDefault();
          void reconcileNow();
        }}
      >
        <label>
          Reconcile with
          <select
            value={against?.id ?? ""}
            onChange={(e) => setReference(e.target.value)}
            disabled={!others.length}
          >
            {others.length ? null : <option value="">No other dataset</option>}
            {others.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} · v{d.number ?? "?"}
                {d.synthetic ? " · synthetic" : " · user-supplied"}
              </option>
            ))}
          </select>
        </label>
        <label>
          Price tolerance (bp)
          <input
            type="number"
            min={0}
            max={10000}
            step="any"
            value={tolerance}
            onChange={(e) =>
              setTolerance(
                Math.min(10000, Math.max(0, Number(e.target.value) || 0)),
              )
            }
          />
        </label>
        <Button size="sm" type="submit" disabled={busy || !id || !against}>
          Reconcile
        </Button>
      </form>
      {error || results.error ? (
        <div className="dl-error" role="alert">
          {error || results.error}
        </div>
      ) : null}
      {!result ? (
        results.loading ? (
          <Loading label="Loading quality results…" />
        ) : (
          <p className="dl-muted">No quality result yet.</p>
        )
      ) : (
        <>
          <div
            className="dl-actions"
            style={{ alignItems: "center", marginBottom: "var(--space-3)" }}
          >
            <StatusBadge
              tone={qualityTone(result.status)}
              symbol={qualitySymbol(result.status)}
            >
              Overall: {result.status}
            </StatusBadge>
            <DataBadge item={result} />
            <span className="dl-muted">
              Version {result.version_id.slice(0, 8)} · config{" "}
              {result.config_version
                ? `v${result.config_version} `
                : result.config_version === 0
                  ? "default "
                  : "ad hoc "}
              <span className="dl-hash">{shortHash(result.config_sha256)}</span>
            </span>
          </div>
          <div className="dl-grid">
            <Metric label="Rules" value={String(result.rules.length)} />
            <Metric label="Failing" value={String(failed)} />
            {Object.entries(result.rows).map(([table, n]) => (
              <Metric
                key={table}
                label={table.replace(/_/g, " ")}
                value={n.toLocaleString("en-US")}
              />
            ))}
          </div>
          {result.validation ? (
            <section className="dl-panel" aria-label="Ingestion validation">
              <h2>
                Ingestion validation ({result.validation.kind}):{" "}
                {result.validation.status}
              </h2>
              <ul
                className="dl-muted"
                style={{ margin: 0, paddingLeft: "1rem" }}
              >
                {validationLines(result.validation).map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </section>
          ) : null}
          <div className="dl-scroll" style={{ maxHeight: "none" }}>
            <table className="dl-diff">
              <caption className="sr-only">Quality rules</caption>
              <thead>
                <tr>
                  <th scope="col">Status</th>
                  <th scope="col">Rule</th>
                  <th scope="col">Description</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Count</th>
                  <th scope="col">Examples</th>
                </tr>
              </thead>
              <tbody>
                {result.rules.map((rule) => (
                  <tr key={rule.id}>
                    <td>
                      <StatusBadge
                        tone={
                          rule.status === "fail"
                            ? rule.severity === "error"
                              ? "negative"
                              : "warning"
                            : rule.status === "warn"
                              ? "warning"
                              : qualityTone(
                                  rule.status === "pass" ? "pass" : null,
                                )
                        }
                        symbol={
                          rule.status === "fail"
                            ? "✕"
                            : rule.status === "warn"
                              ? "!"
                              : rule.status === "pass"
                                ? "✓"
                                : "–"
                        }
                      >
                        {rule.status}
                      </StatusBadge>
                    </td>
                    <td>{rule.label}</td>
                    <td
                      style={{ whiteSpace: "normal", textAlign: "left" }}
                      className="dl-muted"
                    >
                      {rule.description}
                      {rule.note ? <div>{rule.note}</div> : null}
                      {rule.metrics ? (
                        <details>
                          <summary>Metrics</summary>
                          <pre className="dl-json">
                            {JSON.stringify(rule.metrics, null, 2)}
                          </pre>
                        </details>
                      ) : null}
                    </td>
                    <td>{rule.severity}</td>
                    <td className="num">{rule.count}</td>
                    <td style={{ textAlign: "left" }}>
                      {rule.examples.length ? (
                        <details>
                          <summary className="dl-muted">
                            {rule.examples.length} shown
                          </summary>
                          <pre className="dl-json">
                            {JSON.stringify(rule.examples, null, 2)}
                          </pre>
                        </details>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {id && dataset ? (
        <>
          <QualityConfigPanel key={id} datasetId={id} onSaved={reloadCatalog} />
          <DriftPanel
            key={`drift:${id}`}
            datasetId={id}
            versions={dataset.versions}
          />
        </>
      ) : null}
    </>
  );
}
