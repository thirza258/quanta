import { Button, StatusBadge } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { qualitySymbol, qualityTone } from "@/features/data/model/labels";
import {
  type DriftView,
  type Histogram,
  histogramBars,
} from "@/features/data/model/qualityConfig";
import { BarChart3 } from "lucide-react";
import { useState } from "react";

const fixed = (x: number | null | undefined, digits = 4) =>
  x === null || x === undefined ? "—" : x.toFixed(digits);

/**
 * Distribution drift of a store's latest version, per security: the two-sample KS
 * statistic on log returns and the PSI on volume against their thresholds. The
 * comparison is the last sessions against the ones before them, or the latest
 * version against an earlier one. The same calculation as the drift rule.
 */
export function DriftPanel({
  datasetId,
  versions,
}: {
  datasetId: string;
  versions: number;
}) {
  const [mode, setMode] = useState<"window" | "version">("window");
  const [recent, setRecent] = useState("60");
  const [reference, setReference] = useState("250");
  const [base, setBase] = useState("");
  const [view, setView] = useState<DriftView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(securityId?: string) {
    setBusy(true);
    setError("");
    try {
      const sessions = (text: string) =>
        text.trim() === "" ? undefined : Number(text);
      setView(
        await dataApi.drift(datasetId, {
          mode,
          recentSessions: mode === "window" ? sessions(recent) : undefined,
          referenceSessions:
            mode === "window" ? sessions(reference) : undefined,
          base: mode === "version" ? sessions(base) : undefined,
          securityId,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="dl-panel" aria-label="Distribution drift">
      <h2>Distribution drift</h2>
      <div className="dl-form">
        <label>
          Compare
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as "window" | "version")}
          >
            <option value="window">Recent sessions against earlier ones</option>
            <option value="version" disabled={versions < 2}>
              This version against an earlier one
            </option>
          </select>
        </label>
        {mode === "window" ? (
          <>
            <label>
              Recent sessions
              <input
                inputMode="numeric"
                value={recent}
                onChange={(e) => setRecent(e.target.value)}
              />
            </label>
            <label>
              Reference sessions
              <input
                inputMode="numeric"
                value={reference}
                onChange={(e) => setReference(e.target.value)}
              />
            </label>
          </>
        ) : (
          <label>
            Earlier version
            <input
              inputMode="numeric"
              placeholder={`${Math.max(1, versions - 1)} (the previous one)`}
              value={base}
              onChange={(e) => setBase(e.target.value)}
            />
          </label>
        )}
        <Button
          size="sm"
          tone="primary"
          icon={<BarChart3 size={14} />}
          disabled={busy}
          onClick={() => void load()}
        >
          Compare
        </Button>
      </div>
      {error ? (
        <div className="dl-error" role="alert">
          {error}
        </div>
      ) : null}
      {view ? <DriftResult view={view} busy={busy} onPick={load} /> : null}
    </section>
  );
}

function DriftResult({
  view,
  busy,
  onPick,
}: {
  view: DriftView;
  busy: boolean;
  onPick: (securityId: string) => Promise<void>;
}) {
  const span = (s: [string, string] | null) => (s ? `${s[0]} to ${s[1]}` : "—");
  return (
    <>
      <p className="dl-muted">
        {view.mode === "version"
          ? `Version ${view.checked_version} (${span(view.recent)}) against version ${view.reference_version} (${span(view.reference)}).`
          : `Recent ${span(view.recent)} against reference ${span(view.reference)}.`}{" "}
        A security warns or fails when KS exceeds its critical value, or PSI
        exceeds both its threshold and the no-drift bound for the sample sizes.
        {view.skipped.length
          ? ` ${view.skipped.length} securit${view.skipped.length === 1 ? "y has" : "ies have"} too few returns to compare.`
          : ""}
      </p>
      <div className="dl-scroll">
        <table className="dl-diff">
          <caption className="sr-only">Drift by security</caption>
          <thead>
            <tr>
              <th scope="col">Status</th>
              <th scope="col">Security</th>
              <th scope="col">Returns (recent / ref.)</th>
              <th scope="col">KS</th>
              <th scope="col">KS warn at</th>
              <th scope="col">PSI</th>
              <th scope="col">PSI warn at</th>
              <th scope="col">Detail</th>
            </tr>
          </thead>
          <tbody>
            {view.securities.map((row) => (
              <tr key={row.security_id}>
                <td>
                  <StatusBadge
                    tone={qualityTone(row.status)}
                    symbol={qualitySymbol(row.status)}
                  >
                    {row.status}
                  </StatusBadge>
                </td>
                <td style={{ textAlign: "left" }}>{row.security_id}</td>
                <td className="num">
                  {row.n_recent} / {row.n_reference}
                </td>
                <td className="num">{fixed(row.ks)}</td>
                <td className="num">{fixed(row.ks_critical_warn)}</td>
                <td className="num">{fixed(row.psi)}</td>
                <td className="num">{fixed(row.psi_critical_warn)}</td>
                <td>
                  <Button
                    size="sm"
                    disabled={busy}
                    aria-label={`Histograms for ${row.security_id}`}
                    onClick={() => void onPick(row.security_id)}
                  >
                    Histograms
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {view.security ? (
        <div className="dl-two" style={{ marginTop: "var(--space-3)" }}>
          <Bars
            title={`${view.security.security_id}: log returns`}
            histogram={view.security.returns}
          />
          <Bars
            title={`${view.security.security_id}: volume buckets (PSI ${fixed(view.security.volume.psi)})`}
            histogram={view.security.volume}
          />
        </div>
      ) : null}
    </>
  );
}

/** A two-sample histogram as a table: each bucket's share of the reference and the
 * recent sample, with bars scaled to the tallest share. */
function Bars({ title, histogram }: { title: string; histogram: Histogram }) {
  const bars = histogramBars(histogram);
  const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
  return (
    <div className="dl-scroll">
      <table className="dl-diff dl-hist">
        <caption>{title}</caption>
        <thead>
          <tr>
            <th scope="col">Bucket</th>
            <th scope="col">Reference</th>
            <th scope="col">Recent</th>
          </tr>
        </thead>
        <tbody>
          {bars.map((bar, i) => (
            <tr key={bar.label}>
              <td style={{ textAlign: "left" }}>{bar.label}</td>
              <td>
                <span
                  className="dl-hist-bar reference"
                  style={{ width: `${bar.reference * 100}%` }}
                  aria-hidden="true"
                />
                {pct(histogram.reference[i] ?? 0)}
              </td>
              <td>
                <span
                  className="dl-hist-bar recent"
                  style={{ width: `${bar.recent * 100}%` }}
                  aria-hidden="true"
                />
                {pct(histogram.recent[i] ?? 0)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
