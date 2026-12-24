import { PageHeader } from "@/design-system";
import { marketApi } from "@/features/marketsim/api/client";
import { SimulatedNotice } from "@/features/marketsim/components/bits";
import {
  auctionRows,
  differences,
  marketRows,
  type Row,
} from "@/features/marketsim/model/compare";
import type {
  Analytics,
  Simulation,
  SimulationSummary,
} from "@/features/marketsim/model/types";
import { instant, shortId } from "@/features/risk/model/format";
import { Loading } from "@/shared/components/ui";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

type Side = { simulation: Simulation; analytics: Analytics };

function Table({
  title,
  rows,
  a,
  b,
}: {
  title: string;
  rows: Row[];
  a: string;
  b: string;
}) {
  return (
    <section className="dl-panel">
      <h2>{title}</h2>
      {rows.length === 0 ? (
        <p className="dl-muted">No differences.</p>
      ) : (
        <table className="rl-matrix">
          <thead>
            <tr>
              <th scope="col" />
              <th scope="col">{a}</th>
              <th scope="col">{b}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.label}
                className={r.differs ? "ms-differs" : undefined}
              >
                <th scope="row">{r.label}</th>
                <td>{r.a}</td>
                <td>{r.b}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

/**
 * Two stored simulations side by side (labs PRD §5.2E and exercise 6: continuous
 * trading against call auctions). Rows that differ are marked; the configuration
 * differences say what was changed between the runs.
 */
export default function ComparePage() {
  const [params, setParams] = useSearchParams();
  const [list, setList] = useState<SimulationSummary[] | null>(null);
  const [sides, setSides] = useState<[Side, Side] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const a = params.get("a") ?? "";
  const b = params.get("b") ?? "";

  useEffect(() => {
    marketApi.list().then(setList, (e: Error) => setError(e.message));
  }, []);
  useEffect(() => {
    setSides(null);
    setError(null);
    if (!a || !b) return;
    let live = true;
    const load = async (id: string): Promise<Side> => ({
      simulation: await marketApi.get(id),
      analytics: await marketApi.analytics(id),
    });
    Promise.all([load(a), load(b)]).then(
      (pair) => live && setSides(pair),
      (e: Error) => live && setError(e.message),
    );
    return () => {
      live = false;
    };
  }, [a, b]);

  const choose = (key: "a" | "b", value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };
  const label = (s: SimulationSummary) =>
    `${shortId(s.id)} · seed ${s.seed} · ${instant(s.created_at)}`;

  return (
    <>
      <PageHeader
        eyebrow="Market Simulator"
        title="Compare two simulations"
        subtitle="Run the same market twice with one change, for example with and without an opening or closing call, and compare price discovery side by side."
        actions={
          <Link className="text-link" to="/simulator/markets">
            All simulations
          </Link>
        }
      />
      <SimulatedNotice />
      {list === null && !error ? (
        <Loading label="Loading simulations…" />
      ) : null}
      {list ? (
        <section className="dl-panel dl-form">
          {(["a", "b"] as const).map((key) => (
            <label key={key}>
              {key === "a" ? "Run A" : "Run B"}
              <select
                value={key === "a" ? a : b}
                onChange={(e) => choose(key, e.target.value)}
              >
                <option value="">Choose a simulation…</option>
                {list.map((s) => (
                  <option key={s.id} value={s.id}>
                    {label(s)}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </section>
      ) : null}
      {error ? (
        <p className="dl-error" role="alert">
          {error}
        </p>
      ) : null}
      {a && b && !sides && !error ? (
        <Loading label="Loading both runs…" />
      ) : null}
      {sides ? (
        <div className="ms-compare">
          <Table
            title="Market"
            a={`A · ${shortId(a)}`}
            b={`B · ${shortId(b)}`}
            rows={marketRows(
              sides[0].analytics,
              sides[1].analytics,
              sides[0].simulation.config.market.price_scale,
              sides[1].simulation.config.market.price_scale,
            )}
          />
          <Table
            title="Call auctions"
            a={`A · ${shortId(a)}`}
            b={`B · ${shortId(b)}`}
            rows={auctionRows(
              sides[0].analytics,
              sides[1].analytics,
              sides[0].simulation.config.market.price_scale,
              sides[1].simulation.config.market.price_scale,
            )}
          />
          <Table
            title="What differs in the configuration"
            a={`A · ${shortId(a)}`}
            b={`B · ${shortId(b)}`}
            rows={differences(
              sides[0].simulation.config,
              sides[1].simulation.config,
            )}
          />
        </div>
      ) : null}
    </>
  );
}
