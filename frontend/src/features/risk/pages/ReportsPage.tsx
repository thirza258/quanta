import { Button, StatusBadge } from "@/design-system";
import { useLoad } from "@/features/data/hooks/useLoad";
import { riskApi } from "@/features/risk/api/client";
import { Tree, VarFigure } from "@/features/risk/components/ui";
import { useRiskLab } from "@/features/risk/context";
import { reportHtml } from "@/features/risk/model/export";
import { instant, pct, shortId } from "@/features/risk/model/format";
import { describeKey, formatKeyValue } from "@/features/risk/model/keys";
import { artifactText, runText } from "@/features/risk/model/links";
import type { ReportSummary } from "@/features/risk/model/types";
import { download } from "@/shared/lib/download";
import { useState } from "react";

/** True when the compared reports do not all hold the same value. */
const differs = (values: unknown[]) =>
  new Set(values.map((value) => JSON.stringify(value ?? null))).size > 1;

/** Risk reports (PRD §7.3): list, compare, export with methodology and provenance. */
export default function ReportsPage() {
  const { reports, reportId, selectReport, report, portfolio, scenarios } =
    useRiskLab();
  const list = reports?.reports ?? [];
  const [picked, setPicked] = useState<string[]>([]);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [onlyDiffering, setOnlyDiffering] = useState(false);
  const comparison = useLoad(
    compareIds.length >= 2 ? () => riskApi.compare(compareIds) : null,
    `compare:${compareIds.join(",")}`,
  );
  const ccy = portfolio?.base_currency ?? "USD";
  const scenarioName = (id: string | null) =>
    id
      ? (scenarios?.scenarios.find((s) => s.id === id)?.name ?? shortId(id))
      : "none";
  const toggle = (id: string) =>
    setPicked((current) =>
      current.includes(id)
        ? current.filter((x) => x !== id)
        : current.length < 5
          ? [...current, id]
          : current,
    );
  const headline = (r: ReportSummary, key: string) => r.headline[key] ?? null;
  const name = report ? `risk-report-${report.id.slice(0, 8)}` : "risk-report";

  return (
    <>
      <section className="dl-panel">
        <div
          className="dl-actions"
          style={{ justifyContent: "space-between", alignItems: "center" }}
        >
          <h2 style={{ margin: 0 }}>
            Reports of {portfolio?.name ?? "this portfolio"}
          </h2>
          <Button
            size="sm"
            disabled={picked.length < 2}
            onClick={() => setCompareIds([...picked])}
          >
            Compare {picked.length ? `(${picked.length})` : ""}
          </Button>
        </div>
        {list.length ? (
          <div className="ds-table-scroll">
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>Compare</th>
                  <th style={{ textAlign: "left" }}>Report</th>
                  <th style={{ textAlign: "left" }}>Scenario</th>
                  <th style={{ textAlign: "left" }}>Research run</th>
                  <th>Seed</th>
                  <th>Config</th>
                  <th>Hist. VaR 95%</th>
                  <th>Hist. ES 95%</th>
                  <th>MC VaR 95%</th>
                  <th>Volatility</th>
                  <th>Max DD</th>
                </tr>
              </thead>
              <tbody>
                {list.map((r) => (
                  <tr
                    key={r.id}
                    className={r.id === reportId ? "rl-row-select" : undefined}
                  >
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Compare report ${shortId(r.id)}`}
                        checked={picked.includes(r.id)}
                        disabled={!picked.includes(r.id) && picked.length >= 5}
                        onChange={() => toggle(r.id)}
                      />
                    </td>
                    <td style={{ textAlign: "left" }}>
                      <button
                        type="button"
                        className="dl-link"
                        onClick={() => selectReport(r.id)}
                      >
                        {r.id === reportId ? "▸ " : ""}
                        {instant(r.created_at)}
                      </button>
                      <span className="rl-sub">{shortId(r.id)}</span>
                    </td>
                    <td
                      style={{
                        fontFamily: "var(--font-sans)",
                        textAlign: "left",
                      }}
                    >
                      {scenarioName(r.scenario_id)}
                    </td>
                    <td
                      style={{
                        fontFamily: "var(--font-sans)",
                        textAlign: "left",
                      }}
                    >
                      {r.run ? runText(r.run) : "none"}
                    </td>
                    <td>{r.seed}</td>
                    <td className="dl-hash" title={r.config_sha256}>
                      {r.config_sha256.slice(0, 10)}
                    </td>
                    <td>
                      <VarFigure value={headline(r, "historical.var.0.95")} />
                    </td>
                    <td>
                      <VarFigure value={headline(r, "historical.es.0.95")} />
                    </td>
                    <td>
                      <VarFigure value={headline(r, "monte_carlo.var.0.95")} />
                    </td>
                    <td>{pct(headline(r, "performance.volatility"))}</td>
                    <td>{pct(headline(r, "performance.max_drawdown"))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="dl-muted">No report yet. Use New report above.</p>
        )}
        <p className="dl-muted" style={{ marginBottom: 0 }}>
          Pick two to five reports to compare. Every report is simulated or
          hypothetical, never actual performance.
        </p>
      </section>
      {comparison.error ? (
        <div className="dl-error" role="alert">
          {comparison.error}
        </div>
      ) : null}
      {comparison.data ? (
        <section className="dl-panel" aria-label="Report comparison">
          <div
            className="dl-actions"
            style={{ alignItems: "center", marginBottom: "var(--space-2)" }}
          >
            <h2 style={{ margin: 0 }}>Comparison</h2>
            <label
              className="dl-muted"
              style={{ display: "inline-flex", gap: 6, alignItems: "center" }}
            >
              <input
                type="checkbox"
                checked={onlyDiffering}
                onChange={(e) => setOnlyDiffering(e.target.checked)}
              />
              Only figures that differ
            </label>
            {(["portfolio", "scenario", "config"] as const).map((key) => (
              <StatusBadge
                key={key}
                tone={comparison.data!.same[key] ? "positive" : "neutral"}
                symbol={comparison.data!.same[key] ? "=" : "≠"}
              >
                {comparison.data!.same[key] ? "same" : "different"} {key}
              </StatusBadge>
            ))}
          </div>
          <div className="ds-table-scroll">
            <table className="rl-matrix">
              <thead>
                <tr>
                  <th>Figure</th>
                  {comparison.data.reports.map((r) => (
                    <th key={r.id} title={r.id}>
                      {shortId(r.id)}
                      <span className="rl-sub">{instant(r.created_at)}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparison.data.rows
                  .filter((row) => !onlyDiffering || differs(row.values))
                  .flatMap((row, index, rows) => {
                    const info = describeKey(row.key);
                    const previous = index
                      ? describeKey(rows[index - 1].key).group
                      : "";
                    const out = [];
                    if (info.group !== previous)
                      out.push(
                        <tr key={`g${info.group}`} className="rl-group">
                          <td colSpan={row.values.length + 1}>{info.group}</td>
                        </tr>,
                      );
                    out.push(
                      <tr
                        key={row.key}
                        className={
                          differs(row.values) ? "rl-differs" : undefined
                        }
                      >
                        <td title={row.key}>{info.label}</td>
                        {row.values.map((value, i) => (
                          <td key={i}>
                            {info.kind === "loss" ? (
                              <VarFigure value={value} />
                            ) : (
                              formatKeyValue(row.key, value, ccy)
                            )}
                          </td>
                        ))}
                      </tr>,
                    );
                    return out;
                  })}
              </tbody>
            </table>
          </div>
          <p className="dl-muted">
            Rows in bold differ between the reports.{" "}
            {comparison.data.disclaimer}
          </p>
        </section>
      ) : null}
      {report ? (
        <>
          <section className="dl-panel">
            <div
              className="dl-actions"
              style={{ justifyContent: "space-between", alignItems: "center" }}
            >
              <h2 style={{ margin: 0 }}>
                Report {shortId(report.id)} · {instant(report.created_at)}
              </h2>
              <div className="dl-actions">
                <Button
                  size="sm"
                  onClick={() => download(`${name}.json`, report)}
                >
                  Export JSON
                </Button>
                <Button
                  size="sm"
                  onClick={() =>
                    download(`${name}.html`, reportHtml(report), "text/html")
                  }
                >
                  Export printable HTML
                </Button>
              </div>
            </div>
            <dl className="rl-lineage">
              <dt>Research run</dt>
              <dd>{runText(report.run)}</dd>
              <dt>Artifact</dt>
              <dd className="dl-hash" title={report.artifact?.sha256}>
                {artifactText(report.artifact)}
              </dd>
            </dl>
            <p className="dl-muted" style={{ marginBottom: 0 }}>
              The JSON is the stored report as the server returned it. The HTML
              is a self-contained page with the label, figures, methodology and
              provenance, to print or keep.
            </p>
          </section>
          <div className="rl-grid-2">
            <section className="dl-panel rl-tree">
              <h2>Methodology</h2>
              <Tree value={report.methodology} />
            </section>
            <section className="dl-panel rl-tree">
              <h2>Provenance</h2>
              <Tree value={report.provenance} />
              <h2 style={{ marginTop: "var(--space-3)" }}>Configuration</h2>
              <Tree value={report.config} />
            </section>
          </div>
        </>
      ) : null}
    </>
  );
}
