import { StatusBadge } from "@/design-system";
import { HBars } from "@/features/risk/components/charts";
import { useReport } from "@/features/risk/components/NeedReport";
import { Kpi, NotComputed, Notes } from "@/features/risk/components/ui";
import {
  amount,
  count,
  level,
  METHOD_LABELS,
  num,
  pct,
} from "@/features/risk/model/format";
import { bookSourceText } from "@/features/risk/model/links";
import type {
  Liquidation,
  LiquidityPosition,
  LvarRow,
} from "@/features/risk/model/types";

function Flag({ row }: { row: LiquidityPosition }) {
  if (row.not_assessed.length)
    return (
      <StatusBadge tone="neutral" symbol="?">
        not assessed
      </StatusBadge>
    );
  return row.liquidatable ? (
    <StatusBadge tone="positive" symbol="✓">
      liquidatable
    </StatusBadge>
  ) : (
    <span title={row.reason}>
      <StatusBadge tone="negative" symbol="✗">
        not liquidatable
      </StatusBadge>
    </span>
  );
}

function PositionsTable({
  rows,
  currency,
}: {
  rows: LiquidityPosition[];
  currency: string;
}) {
  if (!rows.length)
    return (
      <p className="dl-muted">
        No position has liquidity inputs; see the coverage note above.
      </p>
    );
  return (
    <div className="ds-table-scroll">
      <table className="rl-matrix">
        <thead>
          <tr>
            <th>Position</th>
            <th>MV</th>
            <th>Quantity</th>
            <th>ADV</th>
            <th>Spread</th>
            <th>Days to liquidate</th>
            <th>Spread cost (COL)</th>
            <th>Impact</th>
            <th>Expected cost</th>
            <th>Model</th>
            <th>Flag</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td className="dl-mono">{row.id}</td>
              <td>{amount(row.market_value, currency)}</td>
              <td>{count(row.quantity)}</td>
              <td>{count(row.adv)}</td>
              <td>
                {row.spread === null ? "—" : `${num(row.spread * 1e4, 1)} bp`}
              </td>
              <td>{num(row.days_to_liquidate, 2)}</td>
              <td>{amount(row.spread_cost, currency)}</td>
              <td>{amount(row.impact_cost, currency)}</td>
              <td>{amount(row.expected_cost, currency)}</td>
              <td style={{ fontFamily: "var(--font-sans)" }}>
                {row.cost_model}
                {row.input_source === "market_simulation" ? (
                  <span className="rl-sub">simulated book</span>
                ) : null}
              </td>
              <td style={{ fontFamily: "var(--font-sans)" }}>
                <Flag row={row} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function LvarTable({
  lvar,
  currency,
}: {
  lvar: Record<string, LvarRow[]>;
  currency: string;
}) {
  return (
    <table className="rl-matrix">
      <thead>
        <tr>
          <th>Method</th>
          <th>α</th>
          <th>VaR amount</th>
          <th>+ Spread cost</th>
          <th>= LVaR amount</th>
          <th>LVaR of NAV</th>
          <th>Liquidity share</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(lvar).flatMap(([method, rows]) =>
          rows.map((row) => (
            <tr key={`${method}${row.confidence}`}>
              <td>{METHOD_LABELS[method] ?? method.replace(/_/g, " ")}</td>
              <td>{level(row.confidence)}</td>
              <td>{amount(row.var_amount, currency)}</td>
              <td>{amount(row.spread_cost_amount, currency)}</td>
              <td>{amount(row.lvar_amount, currency)}</td>
              <td>{pct(row.lvar)}</td>
              <td>{pct(row.liquidity_share, 1)}</td>
            </tr>
          )),
        )}
      </tbody>
    </table>
  );
}

function LiquidationTable({
  liquidation,
  currency,
}: {
  liquidation: Liquidation | undefined;
  currency: string;
}) {
  if (!liquidation || liquidation.status !== "computed")
    return <NotComputed section={liquidation} name="Liquidation-period VaR" />;
  return (
    <table className="rl-matrix">
      <thead>
        <tr>
          <th>α</th>
          <th>Liquidation VaR</th>
          <th>+ Costs</th>
          <th>= Adjusted loss</th>
          <th>Of NAV</th>
        </tr>
      </thead>
      <tbody>
        {(liquidation.adjusted_loss ?? []).map((row) => (
          <tr key={row.confidence}>
            <td>{level(row.confidence)}</td>
            <td>{amount(row.liquidation_var_amount, currency)}</td>
            <td>{amount(row.cost_amount, currency)}</td>
            <td>{amount(row.loss_amount, currency)}</td>
            <td>{pct(row.loss)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Liquidity analysis (PRD §7.3, §7.2 E): LVaR, days to liquidate, costs, liquidatable flags. */
export default function LiquidityPage() {
  const { report, fallback } = useReport();
  if (!report) return <>{fallback}</>;
  const l = report.results.liquidity;
  const ccy = report.results.portfolio.base_currency;
  const totals = l.totals;
  if (l.status !== "computed" || !totals)
    return (
      <NotComputed
        section={
          l.status === "computed"
            ? {
                status: "incomplete",
                reason: "The stored section has no totals.",
              }
            : l
        }
        name="Liquidity"
        hint="Run a report with the liquidity section (the synthetic fixture inputs)."
      />
    );
  const stressed = l.stressed;
  const horizon = Number(stressed?.parameters.liquidation_horizon_days ?? NaN);
  const days = (stressed?.positions ?? l.positions ?? [])
    .filter((row) => row.days_to_liquidate !== null)
    .map((row) => ({ name: row.id, value: row.days_to_liquidate! }));
  return (
    <>
      <div className="dl-notice" role="note">
        <span>{l.label}</span>
      </div>
      {bookSourceText(l) ? (
        <div className="dl-notice" role="note">
          <span>{bookSourceText(l)}</span>
        </div>
      ) : null}
      {l.coverage && !l.coverage.complete ? (
        <div className="dl-notice" role="status">
          <span>
            Assessed {pct(l.coverage.assessed_share_of_gross, 0)} of gross
            exposure. The costs of {l.coverage.not_assessed.length} position(s)
            without inputs are unknown, not zero:{" "}
            {l.coverage.not_assessed.map((n) => n.id).join(", ")}.
          </span>
        </div>
      ) : null}
      <div className="rl-kpis">
        <Kpi
          label="Spread cost (COL)"
          value={amount(totals.spread_cost, ccy)}
          hint="½|MV|(μ + aσ)"
        />
        <Kpi
          label="Impact cost"
          value={amount(totals.impact_cost, ccy)}
          hint="square-root law"
        />
        {totals.commission_cost ? (
          <Kpi
            label="Commission"
            value={amount(totals.commission_cost, ccy)}
            hint={`${num(Number(l.parameters?.commission_bps ?? NaN), 1)} bp of |MV|`}
          />
        ) : null}
        <Kpi
          label="Expected cost"
          value={amount(totals.expected_cost, ccy)}
          hint={`${pct(totals.expected_cost_fraction)} of NAV`}
        />
        <Kpi
          label="Longest liquidation"
          value={`${num(totals.max_days_to_liquidate, 1)} d`}
          hint={`participation ${pct(Number(l.parameters?.participation ?? NaN), 0)}`}
        />
        {stressed ? (
          <>
            <Kpi
              label="Stressed expected cost"
              value={amount(stressed.totals.expected_cost, ccy)}
            />
            <Kpi
              label="Stressed longest"
              value={`${num(stressed.totals.max_days_to_liquidate, 1)} d`}
              hint={
                Number.isFinite(horizon) ? `horizon ${horizon} d` : undefined
              }
            />
          </>
        ) : null}
      </div>
      <section className="dl-panel">
        <h2>LVaR = VaR + exogenous spread cost, by method</h2>
        <LvarTable lvar={l.lvar ?? {}} currency={ccy} />
      </section>
      <section className="dl-panel">
        <h2>Positions</h2>
        <PositionsTable rows={l.positions ?? []} currency={ccy} />
      </section>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>
            Days to liquidate{stressed ? " (stressed)" : ""}
            {Number.isFinite(horizon) ? ` · horizon ${horizon} d` : ""}
          </h2>
          {days.length ? (
            <HBars
              label="Days to liquidate by position"
              rows={days.map((d) => ({
                ...d,
                tone:
                  Number.isFinite(horizon) && d.value > horizon
                    ? ("neg" as const)
                    : undefined,
              }))}
              format={(v) => `${num(v, 1)} d`}
              valueName="Days"
            />
          ) : (
            <p className="dl-muted">
              No position has a days-to-liquidate figure.
            </p>
          )}
          {days.length && Number.isFinite(horizon) ? (
            <p className="dl-muted">
              Bars in the loss colour need longer than the horizon.
            </p>
          ) : null}
        </section>
        <section className="dl-panel">
          <h2>Liquidation-period VaR and adjusted loss</h2>
          <LiquidationTable liquidation={l.liquidation} currency={ccy} />
          <p className="dl-muted">
            Follows the liquidation schedule ({l.liquidation?.days ?? "—"}{" "}
            days), not the report horizon.
          </p>
        </section>
      </div>
      {stressed ? (
        <section className="dl-panel">
          <h2>Liquidity deterioration (the report&apos;s scenario)</h2>
          <dl className="dl-kv" style={{ marginBottom: "var(--space-3)" }}>
            {Object.entries(stressed.parameters).map(([key, value]) => (
              <div key={key} style={{ display: "contents" }}>
                <dt>{key.replace(/_/g, " ")}</dt>
                <dd>{value === null ? "—" : String(value)}</dd>
              </div>
            ))}
          </dl>
          <PositionsTable rows={stressed.positions} currency={ccy} />
          {stressed.beyond_horizon?.length ? (
            <>
              <h2 style={{ marginTop: "var(--space-3)" }}>
                Beyond the horizon
              </h2>
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th>Position</th>
                    <th>Days needed</th>
                    <th>Left after horizon</th>
                    <th>Value left</th>
                    <th>Participation needed</th>
                    <th>Feasible</th>
                  </tr>
                </thead>
                <tbody>
                  {stressed.beyond_horizon.map((row) => (
                    <tr key={row.id}>
                      <td className="dl-mono">{row.id}</td>
                      <td>{num(row.days_to_liquidate, 1)}</td>
                      <td>{count(row.remaining_quantity)}</td>
                      <td>{amount(row.remaining_value, ccy)}</td>
                      <td>{pct(row.required_participation, 0)}</td>
                      <td style={{ fontFamily: "var(--font-sans)" }}>
                        {row.feasible ? (
                          <StatusBadge tone="warning" symbol="!">
                            feasible at higher participation
                          </StatusBadge>
                        ) : (
                          <StatusBadge tone="negative" symbol="✗">
                            not feasible
                          </StatusBadge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : null}
          <h2 style={{ marginTop: "var(--space-3)" }}>Stressed LVaR</h2>
          <LvarTable lvar={stressed.lvar} currency={ccy} />
          <h2 style={{ marginTop: "var(--space-3)" }}>
            Stressed liquidation-period VaR
          </h2>
          <LiquidationTable liquidation={stressed.liquidation} currency={ccy} />
        </section>
      ) : null}
      <div className="rl-grid-2">
        <Notes title="Assumptions" items={l.assumptions} />
        <Notes title="Limitations" items={l.limitations} />
      </div>
    </>
  );
}
