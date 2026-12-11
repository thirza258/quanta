import { StatusBadge } from "@/design-system";
import { HBars, Lines, SERIES } from "@/features/risk/components/charts";
import { useReport } from "@/features/risk/components/NeedReport";
import { Kpi, NotComputed, Notes } from "@/features/risk/components/ui";
import { amount, num, pct } from "@/features/risk/model/format";
import { useState } from "react";

/** Counterparty analysis (PRD §7.3, §7.2 F): EE/PFE profiles, CVA, concentration. Simplified. */
export default function CounterpartyPage() {
  const { report, fallback } = useReport();
  const [chosen, setChosen] = useState("");
  if (!report) return <>{fallback}</>;
  const c = report.results.counterparty;
  const ccy = report.results.portfolio.base_currency;
  const totals = c.totals;
  if (c.status !== "computed" || !totals)
    return (
      <NotComputed
        section={
          c.status === "computed"
            ? {
                status: "incomplete",
                reason: "The stored section has no totals.",
              }
            : c
        }
        name="Counterparty"
        hint="Run a report with the counterparty section (the synthetic fixture)."
      />
    );
  const parties = c.counterparties ?? [];
  const party = parties.find((p) => p.id === chosen) ?? parties[0];
  const q = c.parameters?.pfe_quantile ?? 0.95;
  const funded = c.fva?.status === "computed" && totals.fva !== undefined;
  const negative = !!party?.profile.some((point) => point.ene !== undefined);
  return (
    <>
      <div className="dl-notice" role="note">
        <StatusBadge tone="warning" symbol="!">
          Simplified educational model
        </StatusBadge>
        <span>
          {c.model} Not a production valuation, exposure or CVA framework and
          not a regulatory figure. {c.label}
        </span>
      </div>
      <div className="rl-kpis">
        <Kpi
          label="Current exposure"
          value={amount(totals.current_exposure, ccy)}
        />
        <Kpi label="EPE" value={amount(totals.epe, ccy)} />
        <Kpi
          label="CVA (simplified)"
          value={amount(totals.cva, ccy)}
          hint="unilateral, flat hazard"
        />
        <Kpi
          label="CVA, wrong-way scenario"
          value={amount(totals.cva_wrong_way, ccy)}
          hint="a scenario, not a model"
        />
        <Kpi
          label="FVA (simplified)"
          value={funded ? amount(totals.fva, ccy) : "not requested"}
          hint={
            funded
              ? `FBA ${amount(totals.fba, ccy)} − FCA ${amount(totals.fca, ccy)} · ${num(c.fva?.spread_bps, 0)} bp`
              : "set a funding spread in New report"
          }
        />
        <Kpi
          label="Paths"
          value={c.parameters?.simulations ?? "—"}
          hint={`PFE at ${pct(q, 0)}`}
        />
        <Kpi
          label="Concentration (EPE)"
          value={num(c.concentration?.by_epe.effective_number, 2)}
          hint={`largest ${c.concentration?.by_epe.largest ?? "—"}`}
        />
      </div>
      <section className="dl-panel">
        <h2>Counterparties</h2>
        <table className="rl-matrix">
          <thead>
            <tr>
              <th>Counterparty</th>
              <th>Spread</th>
              <th>Recovery</th>
              <th>Current exposure</th>
              <th>EPE</th>
              <th>Effective EPE</th>
              <th>Peak PFE</th>
              <th>CVA</th>
              <th>Wrong-way CVA</th>
              {funded ? (
                <th title="FBA − FCA; negative is a cost">FVA</th>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {parties.map((p) => (
              <tr
                key={p.id}
                className={p === party ? "rl-row-select" : undefined}
              >
                <td>
                  <button
                    type="button"
                    className="dl-link"
                    onClick={() => setChosen(p.id)}
                  >
                    {p === party ? "▸ " : ""}
                    {p.name}
                  </button>
                  <span className="rl-sub">{p.netting_sets.join(", ")}</span>
                </td>
                <td>{num(p.credit_spread_bps, 0)} bp</td>
                <td>{pct(p.recovery, 0)}</td>
                <td>{amount(p.current_exposure, ccy)}</td>
                <td>{amount(p.epe, ccy)}</td>
                <td>{amount(p.effective_epe, ccy)}</td>
                <td>
                  {amount(p.peak_pfe, ccy)}
                  <span className="rl-sub">at {num(p.peak_pfe_time, 2)} y</span>
                </td>
                <td>{amount(p.cva.cva, ccy)}</td>
                <td>
                  {amount(p.wrong_way.cva, ccy)}
                  <span className="rl-sub">
                    × {num(p.wrong_way.cva_ratio, 2)}
                  </span>
                </td>
                {funded ? (
                  <td>
                    {amount(p.fva?.fva, ccy)}
                    <span className="rl-sub">
                      FCA {amount(p.fva?.fca, ccy)} · FBA{" "}
                      {amount(p.fva?.fba, ccy)}
                    </span>
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <div className="rl-grid-2">
        <section className="dl-panel">
          <h2>Exposure profile · {party?.name}</h2>
          {party ? (
            <Lines
              label={`Expected exposure and PFE of ${party.name}`}
              data={party.profile}
              xKey="time"
              series={[
                { key: "ee", name: "EE", color: SERIES[0] },
                {
                  key: "effective_ee",
                  name: "Effective EE",
                  color: SERIES[2],
                  dashed: true,
                },
                { key: "pfe", name: `PFE ${pct(q, 0)}`, color: SERIES[1] },
                ...(negative
                  ? [
                      {
                        key: "ene",
                        name: "ENE (negative exposure)",
                        color: SERIES[3],
                        dashed: true,
                      },
                    ]
                  : []),
              ]}
              xFormat={(v) => `${num(v, 1)} y`}
              yFormat={(v) => amount(v, ccy)}
              className="tall"
            />
          ) : null}
          <p className="dl-muted">
            Simulated exposure over the netting sets&apos; life; separate
            netting sets do not net.
          </p>
        </section>
        <section className="dl-panel">
          <h2>Concentration: share of EPE</h2>
          <HBars
            label="Share of EPE by counterparty"
            rows={Object.entries(c.concentration?.by_epe.shares ?? {}).map(
              ([name, value]) => ({ name, value }),
            )}
            format={(v) => pct(v, 0)}
            className="short"
            valueName="Share of EPE"
          />
          <h2>Share of current exposure</h2>
          <HBars
            label="Share of current exposure by counterparty"
            rows={Object.entries(
              c.concentration?.by_current_exposure.shares ?? {},
            ).map(([name, value]) => ({ name, value }))}
            format={(v) => pct(v, 0)}
            className="short"
            valueName="Share of current exposure"
          />
          <p className="dl-muted">
            HHI {num(c.concentration?.by_epe.hhi, 3)} (EPE) and{" "}
            {num(c.concentration?.by_current_exposure.hhi, 3)} (current).
          </p>
        </section>
      </div>
      {funded ? (
        <section className="dl-panel" aria-labelledby="rl-fva-heading">
          <h2 id="rl-fva-heading">Funding adjustment (FVA), simplified</h2>
          <div className="dl-notice" role="note">
            <StatusBadge tone="warning" symbol="!">
              Simplified educational model
            </StatusBadge>
            <span>{c.fva?.model}</span>
          </div>
          <table className="rl-matrix">
            <thead>
              <tr>
                <th>Counterparty</th>
                <th title="s_f Σ EE(t) Δt DF(t)">FCA (cost)</th>
                <th title="s_f Σ ENE(t) Δt DF(t)">FBA (benefit)</th>
                <th>FVA = FBA − FCA</th>
                <th>CVA, beside it</th>
              </tr>
            </thead>
            <tbody>
              {parties.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{amount(p.fva?.fca, ccy)}</td>
                  <td>{amount(p.fva?.fba, ccy)}</td>
                  <td>{amount(p.fva?.fva, ccy)}</td>
                  <td>{amount(p.cva.cva, ccy)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="dl-muted">
            Flat funding spread s_f = {num(c.fva?.spread_bps, 0)} bp for
            borrowing and lending. {c.fva?.formula}. {c.fva?.sign} CVA is stated
            as a positive charge.
          </p>
        </section>
      ) : null}
      <section className="dl-panel">
        <h2>Netting sets</h2>
        <table className="rl-matrix">
          <thead>
            <tr>
              <th>Netting set</th>
              <th>Counterparty</th>
              <th>Netting</th>
              <th>Collateral</th>
              <th>Value today</th>
              <th>Exposure today</th>
              <th>Netting benefit</th>
              <th>EPE</th>
              <th>Peak PFE</th>
            </tr>
          </thead>
          <tbody>
            {(c.netting_sets ?? []).map((n) => (
              <tr key={n.id}>
                <td className="dl-mono">{n.id}</td>
                <td>{n.counterparty}</td>
                <td>{n.netting ? "yes" : "no"}</td>
                <td>
                  {n.collateral
                    ? `held ${amount(n.current.collateral, ccy)}`
                    : "none"}
                </td>
                <td>{amount(n.current.value, ccy)}</td>
                <td>{amount(n.current.exposure, ccy)}</td>
                <td>{amount(n.current.netting_benefit, ccy)}</td>
                <td>{amount(n.epe, ccy)}</td>
                <td>{amount(n.peak_pfe, ccy)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="dl-muted">
          {c.wrong_way_note} {c.fva?.reason}
        </p>
      </section>
      {c.scenario ? (
        <section className="dl-panel" aria-labelledby="cp-scenario">
          <h2 id="cp-scenario">Under the scenario</h2>
          {c.scenario.status !== "computed" ? (
            <p className="dl-muted">{c.scenario.reason}</p>
          ) : (
            <>
              <table className="rl-matrix">
                <thead>
                  <tr>
                    <th scope="col">Counterparty</th>
                    <th scope="col">Spread (bp)</th>
                    <th scope="col">EPE</th>
                    <th scope="col">EPE change</th>
                    <th scope="col">CVA</th>
                    <th scope="col">CVA change</th>
                  </tr>
                </thead>
                <tbody>
                  {(c.scenario.counterparties ?? []).map((row) => (
                    <tr key={row.id}>
                      <th scope="row">{row.id}</th>
                      <td>{num(row.credit_spread_bps, 0)}</td>
                      <td>{amount(row.epe, ccy)}</td>
                      <td>{amount(row.epe_change, ccy)}</td>
                      <td>{amount(row.cva, ccy)}</td>
                      <td>{amount(row.cva_change, ccy)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="dl-muted">
                {Object.values(c.scenario.how ?? {}).join(" ")}{" "}
                {(c.scenario.not_applied ?? [])
                  .map((item) => `${item.shock}: ${item.reason}`)
                  .join(" ")}{" "}
                {c.scenario.note}
              </p>
            </>
          )}
        </section>
      ) : null}
      <div className="rl-grid-2">
        <Notes title="Assumptions" items={c.assumptions} />
        <Notes title="Limitations" items={c.limitations} />
      </div>
    </>
  );
}
