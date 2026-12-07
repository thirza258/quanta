import {
  csv,
  dollars,
  stamp,
  live,
  working,
} from "@/features/simulator/model/format";
import type {
  DeskView,
  Fundamentals,
  Preferences,
  RunCalendar,
  SimOrder,
  SimRun,
} from "@/features/simulator/model/types";
import CalendarPanel from "@/features/simulator/components/CalendarPanel";
import PerformancePanel from "@/features/simulator/components/PerformancePanel";
import CompanyPanel from "@/features/simulator/components/CompanyPanel";
import { GLOSSARY } from "@/features/simulator/model/glossary";
import {
  SortRow,
  sortRows,
  type Sort,
} from "@/features/simulator/components/SortHeader";
import { download } from "@/shared/lib/download";
import { useState } from "react";
import { Download, PanelBottomClose } from "lucide-react";
import { Link } from "react-router-dom";
export type TradingTab =
  | "Positions"
  | "Open orders"
  | "Order history"
  | "Trade history"
  | "Account history"
  | "Company"
  | "Performance"
  | "Calendar";
export default function PortfolioPanel({
  run,
  tab,
  setTab,
  onSymbol,
  onClose,
  onCancel,
  onAmend,
  onJournal,
  onCollapse,
  disabled,
  fundamentals,
  fundamentalsError,
  statement,
  setStatement,
  desk,
  deskError,
  calendar,
}: {
  run: SimRun;
  tab: TradingTab;
  setTab: (tab: TradingTab) => void;
  onSymbol: (s: string) => void;
  onClose: (s: string, q: number, short?: boolean) => void;
  onCancel: (id: string) => void;
  onAmend: (order: SimOrder) => void;
  onJournal: (order: SimOrder) => void;
  onCollapse: () => void;
  disabled: boolean;
  fundamentals: Fundamentals | null;
  fundamentalsError: string;
  statement: NonNullable<Preferences["statement"]>;
  setStatement: (next: NonNullable<Preferences["statement"]>) => void;
  desk: DeskView | null;
  deskError: string;
  calendar: RunCalendar | null;
}) {
  // One sort per panel, reset when the panel changes: a column that exists on
  // Positions means nothing on Trade history.
  const [sort, setSort] = useState<Sort>(null);
  const [sortedTab, setSortedTab] = useState<TradingTab>(tab);
  if (sortedTab !== tab) {
    setSortedTab(tab);
    setSort(null);
  }
  const orders = tab === "Open orders" ? run.orders.filter(live) : run.orders;
  const exportRows =
    tab === "Positions"
      ? run.positions
      : tab === "Trade history"
        ? run.fills
        : tab === "Account history"
          ? run.ledger
          : tab === "Company"
            ? (fundamentals?.quarters ?? [])
            : tab === "Performance"
              ? (desk?.performance.attribution ?? [])
              : tab === "Calendar"
                ? (calendar?.earnings ?? [])
                : orders;
  return (
    <section className="sim-portfolio" aria-label="Trading panel">
      <div className="sim-panel-tabs">
        <div role="tablist" aria-label="Trading views">
          {(
            [
              "Positions",
              "Open orders",
              "Order history",
              "Trade history",
              "Account history",
              "Company",
              "Performance",
              "Calendar",
            ] as TradingTab[]
          ).map((t) => (
            <button
              key={t}
              role="tab"
              aria-selected={tab === t}
              onClick={() => setTab(t)}
            >
              {t}
              {t === "Positions" ? (
                <span>{run.positions.length}</span>
              ) : t === "Open orders" ? (
                <span>{run.orders.filter(live).length}</span>
              ) : null}
            </button>
          ))}
        </div>
        <div className="sim-panel-actions">
          <button
            className="sim-icon"
            title="Export current table as CSV"
            aria-label="Export table as CSV"
            onClick={() =>
              download(
                `quanta-${tab.toLowerCase().replaceAll(" ", "-")}.csv`,
                csv(exportRows as unknown as Record<string, unknown>[]),
                "text/csv",
              )
            }
          >
            <Download size={15} />
          </button>
          <button
            className="sim-icon"
            aria-label="Collapse trading panel"
            onClick={onCollapse}
          >
            <PanelBottomClose size={16} />
          </button>
        </div>
      </div>
      <div className="sim-table-scroll" role="tabpanel" aria-label={tab}>
        {tab === "Calendar" ? (
          <CalendarPanel
            calendar={calendar}
            error={deskError}
            onSymbol={onSymbol}
          />
        ) : tab === "Performance" ? (
          <PerformancePanel desk={desk} error={deskError} onSymbol={onSymbol} />
        ) : tab === "Company" ? (
          <CompanyPanel
            data={fundamentals}
            error={fundamentalsError}
            statement={statement}
            setStatement={setStatement}
          />
        ) : tab === "Positions" ? (
          <table>
            <SortRow
              sort={sort}
              onSort={setSort}
              columns={[
                { label: "Symbol", key: "symbol" },
                { label: "Shares", key: "quantity" },
                {
                  label: "Average cost",
                  key: "average",
                  help: GLOSSARY.averageCost,
                },
                { label: "Last", key: "mark" },
                { label: "Market value", key: "market_value" },
                {
                  label: "Unrealized P&L",
                  key: "unrealized",
                  help: GLOSSARY.unrealized,
                },
                { label: "Action" },
              ]}
            />
            <tbody>
              {sortRows(run.positions, sort, {
                symbol: (p) => p.symbol,
                quantity: (p) => p.quantity,
                average: (p) => Number(p.average),
                mark: (p) => Number(p.mark),
                market_value: (p) => Number(p.market_value),
                unrealized: (p) => Number(p.unrealized),
              }).map((p) => (
                <tr key={p.symbol}>
                  <td data-label="Symbol">
                    <button
                      className="sim-text-button"
                      onClick={() => onSymbol(p.symbol)}
                    >
                      {p.symbol}
                    </button>
                  </td>
                  <td data-label="Shares">{p.quantity}</td>
                  <td data-label="Average cost">{dollars(p.average)}</td>
                  <td data-label="Last">{dollars(p.mark)}</td>
                  <td data-label="Market value">{dollars(p.market_value)}</td>
                  <td
                    data-label="Unrealized P&L"
                    className={
                      Number(p.unrealized) >= 0 ? "sim-up" : "sim-down"
                    }
                  >
                    {dollars(p.unrealized)}
                  </td>
                  <td data-label="Action">
                    <button
                      className="sim-text-button"
                      disabled={disabled || !p.closable}
                      onClick={() => onClose(p.symbol, p.closable, p.short)}
                    >
                      Close
                    </button>{" "}
                    <button
                      className="sim-text-button"
                      disabled={disabled || !p.closable}
                      onClick={() =>
                        onClose(
                          p.symbol,
                          Math.max(1, Math.floor(p.closable / 2)),
                          p.short,
                        )
                      }
                    >
                      Reduce
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {tab === "Open orders" || tab === "Order history" ? (
          <table>
            <SortRow
              sort={sort}
              onSort={setSort}
              columns={[
                { label: "Time", key: "time" },
                { label: "Symbol", key: "symbol" },
                { label: "Side / type", key: "side" },
                { label: "Shares / filled", key: "quantity" },
                { label: "Price", key: "price" },
                { label: "Status", key: "status" },
                { label: "Actions" },
              ]}
            />
            <tbody>
              {sortRows([...orders].reverse(), sort, {
                time: (o) => o.time,
                symbol: (o) => o.symbol,
                side: (o) => `${o.side} ${o.kind}`,
                quantity: (o) => o.quantity,
                price: (o) => Number(o.limit_price ?? o.stop_price ?? NaN),
                status: (o) => o.status,
              }).map((o) => (
                <tr key={o.id}>
                  <td data-label="Time">{stamp(o.time)}</td>
                  <td data-label="Symbol">
                    <button
                      className="sim-text-button"
                      onClick={() => onSymbol(o.symbol)}
                    >
                      {o.symbol}
                    </button>
                  </td>
                  <td
                    data-label="Side / type"
                    className={o.side === "buy" ? "sim-up" : "sim-down"}
                  >
                    {o.side.toUpperCase()} · {o.kind.replaceAll("_", "-")}
                    {o.role ? (
                      <small className="sim-order-reason">
                        {o.role === "target" ? "Take profit" : "Stop loss"} on
                        the entry above
                      </small>
                    ) : null}
                  </td>
                  <td data-label="Shares / filled">
                    {o.quantity} / {o.filled}
                    <small className="sim-order-reason">
                      {o.quantity - o.filled} remaining
                    </small>
                  </td>
                  <td data-label="Price">
                    {o.kind === "trailing_stop"
                      ? `${o.stop_price ?? "—"} (${o.trail_percent}% trail)`
                      : (o.limit_price ?? o.stop_price ?? "Market")}
                  </td>
                  <td data-label="Status" title={o.reason}>
                    <span className={`sim-order-status ${o.status}`}>
                      {o.status.replaceAll("_", " ")}
                    </span>
                    <small className="sim-order-reason">{o.reason}</small>
                  </td>
                  <td data-label="Actions">
                    {working(o) ? (
                      <>
                        <button
                          className="sim-text-button"
                          disabled={disabled}
                          onClick={() => onCancel(o.id)}
                        >
                          Cancel
                        </button>{" "}
                        {o.kind !== "market" && o.kind !== "trailing_stop" ? (
                          <button
                            className="sim-text-button"
                            disabled={disabled}
                            onClick={() => onAmend(o)}
                          >
                            Edit
                          </button>
                        ) : null}
                      </>
                    ) : null}{" "}
                    <button
                      className="sim-text-button"
                      onClick={() => onJournal(o)}
                    >
                      Journal
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {tab === "Trade history" ? (
          <table>
            <SortRow
              sort={sort}
              onSort={setSort}
              columns={[
                { label: "Filled at", key: "time" },
                { label: "Symbol", key: "symbol" },
                { label: "Side", key: "side" },
                { label: "Shares", key: "quantity" },
                { label: "Fill price", key: "price" },
                { label: "Fee", key: "fee" },
                {
                  label: "Realized P&L",
                  key: "realized",
                  help: GLOSSARY.realized,
                },
                { label: "Journal" },
              ]}
            />
            <tbody>
              {sortRows([...run.fills].reverse(), sort, {
                time: (f) => f.time,
                symbol: (f) => f.symbol,
                side: (f) => f.side,
                quantity: (f) => f.quantity,
                price: (f) => Number(f.price),
                fee: (f) => Number(f.fee),
                realized: (f) => Number(f.realized),
              }).map((f) => (
                <tr key={f.id}>
                  <td data-label="Filled at">{stamp(f.time)}</td>
                  <td data-label="Symbol">
                    <button
                      className="sim-text-button"
                      onClick={() => onSymbol(f.symbol)}
                    >
                      {f.symbol}
                    </button>
                  </td>
                  <td
                    data-label="Side"
                    className={f.side === "buy" ? "sim-up" : "sim-down"}
                  >
                    {f.side.toUpperCase()}
                  </td>
                  <td data-label="Shares">{f.quantity}</td>
                  <td data-label="Fill price">{dollars(f.price)}</td>
                  <td data-label="Fee">{dollars(f.fee)}</td>
                  <td
                    data-label="Realized P&L"
                    className={Number(f.realized) >= 0 ? "sim-up" : "sim-down"}
                  >
                    {dollars(f.realized)}
                  </td>
                  <td data-label="Journal" title={f.note}>
                    {f.note.slice(0, 70) || "—"}{" "}
                    {f.lesson ? (
                      <Link
                        className="sim-text-button"
                        to={`/learn/${f.lesson}`}
                      >
                        Lesson {f.lesson}
                      </Link>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {tab === "Account history" ? (
          <table>
            <SortRow
              sort={sort}
              onSort={setSort}
              columns={[
                { label: "Time", key: "time" },
                { label: "Event", key: "description" },
                { label: "Cash change", key: "amount" },
                { label: "Cash balance", key: "cash" },
              ]}
            />
            <tbody>
              {sortRows([...run.ledger].reverse(), sort, {
                time: (e) => e.time,
                description: (e) => e.description,
                amount: (e) => Number(e.amount),
                cash: (e) => Number(e.cash),
              }).map((e) => (
                <tr key={e.id}>
                  <td data-label="Time">{stamp(e.time)}</td>
                  <td data-label="Event">{e.description}</td>
                  <td
                    data-label="Cash change"
                    className={Number(e.amount) >= 0 ? "sim-up" : "sim-down"}
                  >
                    {dollars(e.amount)}
                  </td>
                  <td data-label="Cash balance">{dollars(e.cash)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {!exportRows.length &&
        !["Company", "Performance", "Calendar"].includes(tab) ? (
          <div className="sim-empty-table">
            <strong>
              {tab === "Positions"
                ? "Your next idea starts on the chart."
                : `No ${tab.toLowerCase()} yet.`}
            </strong>
            <span>
              {tab === "Positions"
                ? "Place a paper order, then advance replay to see its execution."
                : "Confirmed activity will appear here automatically."}
            </span>
          </div>
        ) : null}
      </div>
    </section>
  );
}
