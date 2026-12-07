import { simApi } from "@/features/simulator/api/client";
import type { Bootstrap } from "@/features/simulator/model/types";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { Metric, StatusBadge, format } from "@/design-system";
import { ArrowRight, ChartNoAxesCombined, Microscope } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

/**
 * The parts of the overview that are not about lessons (§8.1): the paper
 * account, research in progress, and whether the workspace is synchronised.
 *
 * Each block renders what the workspace actually holds. A reader with no
 * paper account sees an invitation to open one, not a row of zeroes — §9's
 * rule that a missing figure and a zero are different states applies to a
 * whole panel as much as to one cell.
 */
export default function WorkspaceSummary() {
  const { state, online, saveStatus } = useWorkspace();
  const [account, setAccount] = useState<Bootstrap["run"] | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "unavailable">(
    "loading",
  );

  useEffect(() => {
    let cancelled = false;
    simApi<Bootstrap>("")
      .then((bootstrap) => {
        if (cancelled) return;
        setAccount(bootstrap.run);
        setStatus("ready");
      })
      .catch(() => {
        // The dashboard must still render when the simulator is unreachable.
        if (!cancelled) setStatus("unavailable");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const openPositions = account?.positions.length ?? 0;
  // §8.1 asks for recent trading activity. The fills are what actually
  // happened — an order that is still working has not traded, and showing it
  // here would say the account did something it has not done.
  const recent = [...(account?.fills ?? [])].reverse().slice(0, 4);
  const unrealized = account?.positions.reduce(
    (total, position) => total + Number(position.unrealized ?? 0),
    0,
  );

  return (
    <div className="workspace-summary">
      <section className="summary-card" aria-labelledby="summary-account">
        <div className="summary-head">
          <h2 id="summary-account">
            <ChartNoAxesCombined size={16} aria-hidden="true" />
            Paper trading account
          </h2>
          <StatusBadge tone="info">Simulated</StatusBadge>
        </div>

        {status === "loading" ? (
          <p className="summary-note">Checking your paper account…</p>
        ) : status === "unavailable" ? (
          <p className="summary-note">
            The simulator is unreachable from here. Your confirmed trades are
            held on the server and will appear when it reconnects.
          </p>
        ) : !account ? (
          <>
            <p className="summary-note">
              No paper account is open. Opening one creates a simulated
              portfolio; no real money is involved at any point.
            </p>
            <Link to="/simulator" className="button secondary small">
              Open the simulator
              <ArrowRight size={15} />
            </Link>
          </>
        ) : (
          <>
            <div className="summary-metrics">
              <Metric
                label="Account equity"
                value={format.currency(Number(account.equity))}
                help="Cash plus the current value of everything the account holds."
              />
              <Metric
                label="Available cash"
                value={format.currency(Number(account.cash))}
                help="Money not already committed to a position or a working order."
              />
              <Metric
                label="Open positions"
                value={format.shares(openPositions)}
                hint={openPositions === 0 ? "Nothing held" : undefined}
              />
              <Metric
                label="Unrealised P&L"
                value={format.currency(unrealized)}
                change={
                  unrealized === undefined
                    ? undefined
                    : format.currency(unrealized)
                }
                changeDirection={
                  unrealized === undefined || unrealized === 0
                    ? "flat"
                    : unrealized > 0
                      ? "up"
                      : "down"
                }
                help="Profit or loss on positions you have not closed yet."
              />
            </div>
            {recent.length ? (
              <div className="summary-activity">
                <h3>Recent activity</h3>
                <ul>
                  {recent.map((fill) => (
                    <li key={fill.id}>
                      <span
                        className={fill.side === "buy" ? "sim-up" : "sim-down"}
                      >
                        {fill.side === "buy" ? "Bought" : "Sold"}
                      </span>
                      <strong>
                        {format.shares(fill.quantity)} {fill.symbol}
                      </strong>
                      <span className="num">
                        {format.currency(Number(fill.price))}
                      </span>
                      <time dateTime={new Date(fill.time * 1000).toISOString()}>
                        {new Date(fill.time * 1000).toLocaleDateString(
                          undefined,
                          {
                            month: "short",
                            day: "numeric",
                          },
                        )}
                      </time>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="summary-note">
                No trades yet. The account is open and funded; nothing has been
                bought or sold in it.
              </p>
            )}
            <Link to="/simulator" className="text-link">
              Go to the terminal
              <ArrowRight size={15} />
            </Link>
          </>
        )}
      </section>

      <section className="summary-card" aria-labelledby="summary-research">
        <div className="summary-head">
          <h2 id="summary-research">
            <Microscope size={16} aria-hidden="true" />
            Research
          </h2>
          <StatusBadge tone={state.experiments.length ? "positive" : "neutral"}>
            {state.experiments.length
              ? `${state.experiments.length} saved`
              : "Nothing saved yet"}
          </StatusBadge>
        </div>
        <div className="summary-metrics">
          <Metric
            label="Experiments run"
            value={format.shares(state.runs)}
            help="Backtests and simulations you have executed in this workspace."
          />
          <Metric
            label="Saved experiments"
            value={format.shares(state.experiments.length)}
          />
          <Metric
            label="Research notes"
            value={format.shares(state.notes.length)}
          />
        </div>
        <Link to="/research" className="text-link">
          Open the experiment registry
          <ArrowRight size={15} />
        </Link>
      </section>

      <section
        className="summary-card summary-sync"
        aria-labelledby="summary-sync"
      >
        <div className="summary-head">
          <h2 id="summary-sync">Workspace</h2>
          <StatusBadge
            tone={online ? "positive" : "warning"}
            symbol={online ? "●" : "○"}
          >
            {online ? "Synchronised" : "Local only"}
          </StatusBadge>
        </div>
        <p className="summary-note">
          {online
            ? saveStatus
            : "Your work is saved on this device and will sync when the connection returns."}
        </p>
      </section>
    </div>
  );
}
