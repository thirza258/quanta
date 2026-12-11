import { Button, DataTable, type Column } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { useLoad } from "@/features/data/hooks/useLoad";
import { riskApi } from "@/features/risk/api/client";
import { HBars } from "@/features/risk/components/charts";
import { DataLabel, Kpi } from "@/features/risk/components/ui";
import { useRiskLab } from "@/features/risk/context";
import {
  amount,
  count,
  instant,
  num,
  pct,
  shortId,
} from "@/features/risk/model/format";
import type {
  Grouping,
  Portfolio,
  PortfolioSummary,
  Position,
} from "@/features/risk/model/types";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";
import { Link } from "react-router-dom";

const GROUPINGS = [
  ["by_asset_class", "Asset class"],
  ["by_currency", "Currency"],
  ["by_sector", "Sector"],
  ["by_industry", "Industry"],
] as const;

/** Portfolio overview (PRD §7.3): what is held, how it is allocated, the exposures. */
export default function PortfolioPage() {
  const {
    portfolios,
    portfolio,
    portfolioId,
    portfolioError,
    selectPortfolio,
  } = useRiskLab();
  const rows = portfolios?.portfolios ?? [];
  const columns: Column<PortfolioSummary>[] = [
    {
      key: "name",
      header: "Portfolio",
      value: (p) => p.name,
      cell: (p) => (
        <button
          type="button"
          className="dl-link"
          aria-current={p.id === portfolioId ? "true" : undefined}
          onClick={() => selectPortfolio(p.id)}
        >
          {p.id === portfolioId ? "▸ " : ""}
          {p.name}
        </button>
      ),
    },
    { key: "data", header: "Data", cell: (p) => <DataLabel item={p} /> },
    {
      key: "nav",
      header: "NAV",
      align: "right",
      value: (p) => p.nav,
      cell: (p) => amount(p.nav, p.base_currency),
    },
    {
      key: "positions",
      header: "Positions",
      align: "right",
      value: (p) => p.positions,
      cell: (p) => p.positions,
    },
    {
      key: "history",
      header: "History",
      align: "right",
      value: (p) => p.history?.periods ?? null,
      cell: (p) => (p.history ? `${p.history.periods} periods` : "none"),
      secondary: true,
    },
    {
      key: "created",
      header: "Created",
      value: (p) => p.created_at,
      cell: (p) => instant(p.created_at),
      secondary: true,
    },
  ];
  return (
    <>
      <div className="rl-grid-2 rl-wide-left">
        <section className="dl-panel">
          <h2>Portfolios</h2>
          <DataTable
            caption="Risk lab portfolios"
            columns={columns}
            rows={rows}
            rowKey={(p) => p.id}
            emptyTitle="No portfolio yet"
            emptyBody="Load the synthetic fixture, or build one from a universe snapshot."
          />
        </section>
        <CreatePortfolio />
      </div>
      {portfolioError ? (
        <div className="dl-error" role="alert">
          {portfolioError}
        </div>
      ) : null}
      {portfolioId && !portfolio ? (
        <Loading label="Loading the portfolio…" />
      ) : null}
      {portfolio ? <PortfolioDetail portfolio={portfolio} /> : null}
    </>
  );
}

function CreatePortfolio() {
  const { reloadPortfolios, selectPortfolio } = useRiskLab();
  const datasets = useLoad(() => dataApi.list(), "datasets");
  const all = datasets.data?.datasets ?? [];
  const snapshots = all.filter((d) => d.kind === "universe_snapshot");
  const stores = all.filter((d) => d.kind === "security_store");
  const [snapshot, setSnapshot] = useState("");
  const [nav, setNav] = useState("1000000");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [failure, setFailure] = useState("");
  const chosen = snapshots.find((d) => d.id === snapshot) ?? snapshots[0];

  async function act(label: string, work: () => Promise<{ id: string }>) {
    setBusy(label);
    setFailure("");
    setMessage("");
    try {
      const created = await work();
      reloadPortfolios();
      selectPortfolio(created.id);
      setMessage(`${label}: done.`);
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy("");
    }
  }

  return (
    <section className="dl-panel">
      <h2>New portfolio</h2>
      <p className="dl-muted" style={{ marginTop: 0 }}>
        Portfolios are written once. The synthetic fixture is a labelled, seeded
        multi-asset portfolio with 756 periods of made-up returns; a universe
        snapshot gives an equal-weighted portfolio of its members with their
        returns (synthetic when the snapshot is).
      </p>
      <div className="dl-actions" style={{ marginBottom: "var(--space-3)" }}>
        <Button
          tone="primary"
          size="sm"
          disabled={!!busy}
          onClick={() => act("Synthetic fixture", () => riskApi.loadFixture())}
        >
          {busy === "Synthetic fixture" ? "Loading…" : "Load synthetic fixture"}
        </Button>
      </div>
      <div className="dl-form">
        <label className="dl-wide">
          Universe snapshot (M4)
          <select
            value={chosen?.id ?? ""}
            onChange={(e) => setSnapshot(e.target.value)}
            disabled={!snapshots.length}
          >
            {snapshots.length ? null : (
              <option value="">No snapshot yet</option>
            )}
            {snapshots.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          NAV
          <input
            type="number"
            min={1}
            value={nav}
            onChange={(e) => setNav(e.target.value)}
          />
        </label>
        <label>
          Name <span className="rl-unit">(optional)</span>
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <div>
          <Button
            size="sm"
            disabled={!chosen || !!busy || !(Number(nav) > 0)}
            onClick={() =>
              act("From snapshot", () =>
                riskApi.fromSnapshot({
                  dataset_id: chosen!.id,
                  nav: Number(nav),
                  ...(name.trim() ? { name: name.trim() } : {}),
                }),
              )
            }
          >
            {busy === "From snapshot" ? "Building…" : "Build from snapshot"}
          </Button>
        </div>
      </div>
      <SnapshotMaker
        stores={stores}
        busy={!!busy}
        onMade={(id) => {
          datasets.reload();
          setSnapshot(id);
        }}
      />
      {message ? (
        <p className="dl-muted" role="status">
          {message}
        </p>
      ) : null}
      {failure || datasets.error ? (
        <div className="dl-error" role="alert">
          {failure || datasets.error}
        </div>
      ) : null}
    </section>
  );
}

/** Materialize a universe snapshot from a security store, when none exists yet. */
function SnapshotMaker({
  stores,
  busy,
  onMade,
}: {
  stores: { id: string; name: string }[];
  busy: boolean;
  onMade: (id: string) => void;
}) {
  const [store, setStore] = useState("");
  const storeId = stores.some((s) => s.id === store)
    ? store
    : (stores[0]?.id ?? "");
  const detail = useLoad(
    storeId ? () => dataApi.get(storeId) : null,
    `store:${storeId}`,
  );
  const universes = [
    ...new Set(
      (detail.data?.versions ?? []).flatMap((v) => v.meta.universes ?? []),
    ),
  ];
  const end = detail.data?.versions.at(-1)?.meta.end ?? "";
  const [universe, setUniverse] = useState("");
  const [asOf, setAsOf] = useState("");
  const [working, setWorking] = useState(false);
  const [failure, setFailure] = useState("");
  const u = universes.includes(universe) ? universe : (universes[0] ?? "");
  const date = asOf || (typeof end === "string" ? end.slice(0, 10) : "");
  return (
    <details style={{ marginTop: "var(--space-3)" }}>
      <summary className="dl-muted">
        Make a universe snapshot from a security store
      </summary>
      {stores.length ? (
        <div className="dl-form" style={{ marginTop: "var(--space-2)" }}>
          <label>
            Security store
            <select value={storeId} onChange={(e) => setStore(e.target.value)}>
              {stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Universe
            <select value={u} onChange={(e) => setUniverse(e.target.value)}>
              {universes.length ? null : <option value="">None</option>}
              {universes.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label>
            As of
            <input
              type="date"
              value={date}
              onChange={(e) => setAsOf(e.target.value)}
            />
          </label>
          <div>
            <Button
              size="sm"
              disabled={busy || working || !u || !date}
              onClick={async () => {
                setWorking(true);
                setFailure("");
                try {
                  const made = await riskApi.snapshotUniverse(storeId, u, date);
                  onMade(made.id);
                } catch (error) {
                  setFailure((error as Error).message);
                } finally {
                  setWorking(false);
                }
              }}
            >
              {working ? "Materializing…" : "Make snapshot"}
            </Button>
          </div>
        </div>
      ) : (
        <p className="dl-muted">
          No security store yet: load the synthetic dataset in the{" "}
          <Link className="dl-link" to="/data-lab">
            Financial Data Lab
          </Link>{" "}
          first.
        </p>
      )}
      {failure ? (
        <div className="dl-error" role="alert">
          {failure}
        </div>
      ) : null}
    </details>
  );
}

function PortfolioDetail({ portfolio }: { portfolio: Portfolio }) {
  const [grouping, setGrouping] =
    useState<(typeof GROUPINGS)[number][0]>("by_asset_class");
  const ccy = portfolio.base_currency;
  const e = portfolio.exposures;
  const c = portfolio.concentration;
  const groups = Object.entries(
    (e[grouping] ?? {}) as Record<string, Grouping>,
  ).sort((a, b) => b[1].gross - a[1].gross);
  const columns: Column<Position>[] = [
    {
      key: "id",
      header: "Id",
      value: (p) => p.id,
      cell: (p) => <span className="dl-mono">{p.id}</span>,
    },
    {
      key: "name",
      header: "Name",
      value: (p) => p.name ?? "",
      cell: (p) => p.name ?? "—",
      secondary: true,
    },
    {
      key: "class",
      header: "Class",
      value: (p) => p.asset_class,
      cell: (p) => p.asset_class,
    },
    {
      key: "ccy",
      header: "Ccy",
      value: (p) => p.currency,
      cell: (p) => p.currency,
    },
    {
      key: "qty",
      header: "Quantity",
      align: "right",
      value: (p) => p.quantity ?? null,
      cell: (p) => count(p.quantity),
    },
    {
      key: "price",
      header: "Price",
      align: "right",
      value: (p) => p.price ?? null,
      cell: (p) => num(p.price),
    },
    {
      key: "mv",
      header: `MV (${ccy})`,
      align: "right",
      value: (p) => p.market_value,
      cell: (p) => amount(p.market_value, ccy),
    },
    {
      key: "w",
      header: "Weight",
      align: "right",
      value: (p) => p.weight,
      cell: (p) => pct(p.weight),
    },
    {
      key: "beta",
      header: "β",
      align: "right",
      value: (p) => p.sensitivities?.beta ?? null,
      cell: (p) => num(p.sensitivities?.beta),
    },
    {
      key: "dur",
      header: "D",
      align: "right",
      value: (p) => p.sensitivities?.duration ?? null,
      cell: (p) => num(p.sensitivities?.duration, 1),
      secondary: true,
    },
    {
      key: "sd",
      header: "SD",
      align: "right",
      value: (p) => p.sensitivities?.spread_duration ?? null,
      cell: (p) => num(p.sensitivities?.spread_duration, 1),
      secondary: true,
    },
    {
      key: "defaulted",
      header: "Defaulted",
      cell: (p) =>
        p.defaulted?.length ? (
          <span
            className="dl-muted"
            title="Sensitivities not given, taken at their defaults"
          >
            {p.defaulted.length} of 5
          </span>
        ) : (
          "none"
        ),
      secondary: true,
    },
  ];
  return (
    <>
      <section className="dl-panel">
        <div
          className="dl-actions"
          style={{ alignItems: "center", marginBottom: "var(--space-2)" }}
        >
          <h2 className="dl-plain" style={{ margin: 0 }}>
            {portfolio.name}
          </h2>
          <DataLabel item={portfolio} />
          <span className="dl-hash" title={portfolio.sha256}>
            sha256 {portfolio.sha256.slice(0, 12)} · {shortId(portfolio.id)}
          </span>
        </div>
        <p className="dl-muted" style={{ margin: 0 }}>
          {portfolio.label} Source: {portfolio.source}
          {portfolio.history
            ? ` History: ${portfolio.history.periods} periods, ${portfolio.history.start} to ${portfolio.history.end} (a time axis only).`
            : " No return history: performance, VaR and Monte Carlo will be unavailable."}
        </p>
      </section>
      <div className="rl-kpis" aria-label="Exposures">
        <Kpi label="NAV" value={amount(e.nav, ccy)} />
        <Kpi
          label="Cash"
          value={amount(e.cash, ccy)}
          hint={pct(e.cash_weight)}
        />
        <Kpi label="Long" value={amount(e.long, ccy)} />
        <Kpi label="Short" value={amount(e.short, ccy)} />
        <Kpi
          label="Gross"
          value={amount(e.gross, ccy)}
          hint={`${num(e.gross_to_nav)}× NAV`}
        />
        <Kpi
          label="Net"
          value={amount(e.net, ccy)}
          hint={`${num(e.net_to_nav)}× NAV`}
        />
        <Kpi
          label="Leverage"
          value={`${num(e.leverage)}×`}
          hint="gross / NAV"
        />
        <Kpi
          label="Effective positions"
          value={num(c.positions.effective_number, 1)}
          hint={`HHI ${num(c.positions.hhi, 3)}`}
        />
        <Kpi
          label="Top 3 weight"
          value={pct(c.top["3"]?.weight)}
          hint={c.largest ? `largest ${c.largest}` : undefined}
        />
      </div>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <div
            className="dl-actions"
            style={{ justifyContent: "space-between", alignItems: "center" }}
          >
            <h2 style={{ margin: 0 }}>Allocation: net weight of NAV</h2>
            <div className="dl-segmented" role="group" aria-label="Group by">
              {GROUPINGS.map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  aria-pressed={grouping === key}
                  onClick={() => setGrouping(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          <HBars
            label={`Net weight by ${grouping.replace("by_", "").replace("_", " ")}`}
            rows={groups.map(([name, g]) => ({ name, value: g.net_weight }))}
            format={(v) => pct(v, 0)}
            valueName="Net weight"
          />
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Group</th>
                <th>Net</th>
                <th>Gross</th>
                <th>Net weight</th>
                <th>Gross weight</th>
              </tr>
            </thead>
            <tbody>
              {groups.map(([name, g]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>{amount(g.net, ccy)}</td>
                  <td>{amount(g.gross, ccy)}</td>
                  <td>{pct(g.net_weight)}</td>
                  <td>{pct(g.gross_weight)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="dl-panel">
          <h2>Concentration and FX</h2>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Basis</th>
                <th>HHI</th>
                <th>Effective number</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ["Positions", c.positions],
                  ["Asset class", c.by_asset_class],
                  ["Sector", c.by_sector],
                  ["Industry", c.by_industry],
                  ["Currency", c.by_currency],
                ] as const
              ).map(([label, h]) =>
                h ? (
                  <tr key={label}>
                    <td>{label}</td>
                    <td>{num(h.hhi, 3)}</td>
                    <td>{num(h.effective_number, 2)}</td>
                  </tr>
                ) : null,
              )}
            </tbody>
          </table>
          <dl className="dl-kv" style={{ marginTop: "var(--space-3)" }}>
            {Object.entries(c.top).map(([n, top]) => (
              <div key={n} style={{ display: "contents" }}>
                <dt>Top {n}</dt>
                <dd>
                  {pct(top.weight)} of NAV · {pct(top.share_of_gross)} of gross
                  · <span className="dl-mono">{top.ids.join(", ")}</span>
                </dd>
              </div>
            ))}
            <dt>FX exposure</dt>
            <dd>
              {Object.keys(e.fx).length
                ? Object.entries(e.fx)
                    .map(([cur, v]) => `${cur} ${amount(v, ccy)}`)
                    .join(" · ")
                : `none: everything is in ${ccy}`}
            </dd>
          </dl>
        </section>
      </div>
      <section className="dl-panel">
        <h2>Positions</h2>
        <DataTable
          caption={`Positions of ${portfolio.name}`}
          columns={columns}
          rows={portfolio.positions}
          rowKey={(p) => p.id}
          exportName={`positions-${portfolio.id.slice(0, 8)}`}
          initialSort={{ key: "w", direction: "desc" }}
        />
      </section>
    </>
  );
}
