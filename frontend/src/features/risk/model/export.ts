// Exports of a stored report: the JSON exactly as the server sent it, and a
// self-contained printable HTML page. The page is a download, not a window the
// app opens, and every string in it is escaped: portfolio, scenario and factor
// names come from their owners.
import { fitHeadline } from "./fitted";
import {
  amount,
  instant,
  level,
  METHOD_LABELS,
  pct,
  signedPct,
  varDisplay,
} from "./format";
import {
  artifactText,
  bookSourceText,
  correlationText,
  runText,
} from "./links";
import type {
  LiquiditySection,
  RiskReport,
  RiskRow,
  ScenarioResult,
} from "./types";

export const NATURE_LABEL = "Simulated / hypothetical — not actual performance";

export function escapeHtml(value: unknown): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const humanKey = (key: string) =>
  key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");

/** Nested methodology or provenance as nested definition lists. */
function tree(value: unknown, depth = 0): string {
  if (value === null || value === undefined) return "<em>none</em>";
  if (Array.isArray(value)) {
    if (!value.length) return "<em>none</em>";
    return `<ul>${value.map((item) => `<li>${tree(item, depth + 1)}</li>`).join("")}</ul>`;
  }
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (!entries.length) return "<em>none</em>";
    if (depth > 6) return `<code>${escapeHtml(JSON.stringify(value))}</code>`;
    return `<dl>${entries
      .map(
        ([key, item]) =>
          `<dt>${escapeHtml(humanKey(key))}</dt><dd>${tree(item, depth + 1)}</dd>`,
      )
      .join("")}</dl>`;
  }
  return escapeHtml(value);
}

function riskTable(rows: [string, RiskRow[]][], currency: string): string {
  const body = rows
    .flatMap(([method, risk]) =>
      risk.map(
        (row) =>
          `<tr><td>${escapeHtml(METHOD_LABELS[method] ?? method)}</td><td>${level(row.confidence)}</td>` +
          `<td class="n">${varDisplay(row.var).text}</td><td class="n">${amount(row.var_amount, currency)}</td>` +
          `<td class="n">${varDisplay(row.es).text}</td><td class="n">${amount(row.es_amount, currency)}</td></tr>`,
      ),
    )
    .join("");
  return `<table><thead><tr><th>Method</th><th>α</th><th>VaR</th><th>VaR amount</th><th>ES</th><th>ES amount</th></tr></thead><tbody>${body}</tbody></table>`;
}

function isScenario(value: unknown): value is ScenarioResult {
  return !!value && typeof value === "object" && "pnl" in value;
}

export function reportHtml(report: RiskReport): string {
  const results = report.results;
  const currency = results.portfolio?.base_currency ?? "USD";
  const provenance = report.provenance as {
    portfolio?: { name?: string };
    scenario?: { name?: string } | null;
  };
  const name = provenance.portfolio?.name ?? report.portfolio_id;
  const rows: [string, RiskRow[]][] = Object.entries(results.var?.methods ?? {})
    .filter(([, method]) => method?.risk?.length)
    .map(([method, result]) => [method, result!.risk!]);
  if (results.monte_carlo?.risk?.length)
    rows.push(["monte_carlo", results.monte_carlo.risk]);
  const scenario = isScenario(results.scenario) ? results.scenario : null;
  const mc = results.monte_carlo;
  const sections: string[] = [];
  sections.push(
    `<h2>Value at Risk and Expected Shortfall</h2><p class="note">Horizon ${escapeHtml(results.var?.horizon ?? report.config.horizon_days)} period(s). Positive figures are losses, as fractions of NAV; a negative figure is a gain at that quantile.</p>${rows.length ? riskTable(rows, currency) : "<p>No VaR was computed.</p>"}`,
  );
  if (mc?.status === "computed")
    sections.push(
      `<h2>Monte Carlo</h2><p>${escapeHtml(mc.model)} model${mc.fit ? ` (${escapeHtml(mc.fit.label)}, fitted to ${escapeHtml(mc.fit.observations)} periods; ${escapeHtml(fitHeadline(mc.fit))})` : ""}, ${escapeHtml(mc.simulations)} paths, seed ${escapeHtml(mc.seed)}; ${escapeHtml(correlationText(mc))}. Loss probability ${pct(mc.loss_probability)}; ruin probability ${pct(mc.ruin_probability)}; mean maximum drawdown ${pct(mc.drawdown?.mean)}.</p>`,
    );
  if (scenario)
    sections.push(
      `<h2>Hypothetical scenario: ${escapeHtml(scenario.name)}</h2><p>P&amp;L ${amount(scenario.pnl, currency)} (${signedPct(scenario.return_on_nav)} of NAV). ${escapeHtml(scenario.source)}</p>`,
    );
  for (const key of ["factors", "liquidity", "counterparty"] as const) {
    const section = results[key] as
      { status?: string; label?: string } | undefined;
    if (section?.status === "computed") {
      const book =
        key === "liquidity"
          ? bookSourceText(section as LiquiditySection)
          : null;
      sections.push(
        `<h2>${humanKey(key)}</h2><p class="note">${escapeHtml(section.label)}</p>${book ? `<p>${escapeHtml(book)}</p>` : ""}`,
      );
    }
  }
  if (results.warnings?.length)
    sections.push(
      `<h2>Warnings</h2><ul>${results.warnings.map((warning) => `<li>${escapeHtml(warning)}</li>`).join("")}</ul>`,
    );
  sections.push(`<h2>Methodology</h2>${tree(report.methodology)}`);
  sections.push(`<h2>Provenance</h2>${tree(report.provenance)}`);
  sections.push(`<h2>Configuration</h2>${tree(report.config)}`);
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Risk report · ${escapeHtml(name)}</title>
<style>
body{font:13px/1.5 system-ui,sans-serif;color:#182230;margin:2rem auto;max-width:960px;padding:0 1rem}
h1{font-size:20px;margin:0 0 .25rem}h2{font-size:15px;margin:1.5rem 0 .5rem;border-bottom:1px solid #c3ccd9;padding-bottom:.25rem}
.label{border:1px solid #e6d2a8;background:#f8efdf;padding:.5rem .75rem;border-radius:4px;margin:1rem 0}
.label strong{display:block}.note{color:#46556b}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #dce2ea;padding:3px 6px;text-align:left}
td.n{text-align:right;font-variant-numeric:tabular-nums;font-family:ui-monospace,monospace}
dl{margin:0 0 0 .75rem;display:grid;grid-template-columns:max-content 1fr;gap:2px 12px}dt{color:#46556b}dd{margin:0;overflow-wrap:anywhere}
code{font-size:11px}@media print{body{margin:0}.label{break-inside:avoid}}
</style></head><body>
<h1>Risk report · ${escapeHtml(name)}</h1>
<p class="note">Report ${escapeHtml(report.id)} · ${escapeHtml(instant(report.created_at))} · configuration ${escapeHtml(report.config_sha256)} · seed ${escapeHtml(report.seed)}${provenance.scenario?.name ? ` · scenario ${escapeHtml(provenance.scenario.name)}` : ""}</p>
<p class="note">Research run: ${escapeHtml(runText(report.run))} · artifact ${escapeHtml(artifactText(report.artifact))}</p>
<div class="label"><strong>${escapeHtml(NATURE_LABEL)}</strong>${escapeHtml(report.disclaimer)}<br>${escapeHtml(report.label)}</div>
${sections.join("\n")}
</body></html>
`;
}
