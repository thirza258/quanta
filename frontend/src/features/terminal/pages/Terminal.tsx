import {
  CHOKEPOINTS,
  INLAND_SEAS,
  LAND,
  LANES,
  project,
  type LonLat,
} from "@/features/terminal/model/geo";
import {
  FREIGHT,
  HELP,
  LABEL,
  SPEEDS,
  STEP_MINUTES,
  change,
  clock,
  createWorld,
  curve,
  curveShape,
  format,
  position,
  queueAt,
  say,
  severityAt,
  step,
  type Group,
  type Instrument,
  type World,
} from "@/features/terminal/model/world";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import "../terminal.css";

const W = 1000;
const H = 444;

const PANELS: Record<string, string> = {
  QUOTES: "quotes",
  WATCH: "quotes",
  CRUDE: "chart",
  CHART: "chart",
  CURVE: "curve",
  LANES: "map",
  MAP: "map",
  SHIPS: "map",
  CHOKE: "choke",
  FREIGHT: "freight",
  CHAT: "chat",
  NEWS: "news",
};

/** The world, stepped `speed` times a second while running. */
function useWorld(seed: number) {
  const world = useRef<World>(createWorld(seed));
  const [, setVersion] = useState(0);
  useEffect(() => {
    world.current = createWorld(seed);
    setVersion((v) => v + 1);
  }, [seed]);
  useEffect(() => {
    const timer = window.setInterval(() => {
      const w = world.current;
      if (w.paused) return;
      for (let i = 0; i < w.speed; i += 1) step(w);
      setVersion((v) => v + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);
  return {
    world: world.current,
    refresh: () => setVersion((v) => v + 1),
  };
}

const signed = (x: number, digits = 2) =>
  `${x >= 0 ? "+" : ""}${x.toFixed(digits)}`;
const tone = (x: number) => (x > 0 ? "tm-up" : x < 0 ? "tm-down" : "");

function Panel({
  id,
  title,
  focus,
  children,
  extra,
}: {
  id: string;
  title: string;
  focus: string | null;
  children: ReactNode;
  extra?: ReactNode;
}) {
  return (
    <section
      id={`tm-${id}`}
      className={`tm-panel tm-p-${id}${focus === id ? " tm-focus" : ""}`}
      aria-labelledby={`tm-${id}-title`}
    >
      <header>
        <h2 id={`tm-${id}-title`}>{title}</h2>
        {extra}
      </header>
      {children}
    </section>
  );
}

function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = high - low || 1;
  const points = values
    .map(
      (v, i) =>
        `${(i / (values.length - 1)) * 80},${18 - ((v - low) / span) * 16}`,
    )
    .join(" ");
  const up = values[values.length - 1] >= values[0];
  return (
    <svg className="tm-spark" viewBox="0 0 80 20" aria-hidden="true">
      <polyline
        className={up ? "tm-line-up" : "tm-line-down"}
        points={points}
      />
    </svg>
  );
}

function LineChart({
  series,
}: {
  series: { name: string; values: number[]; className: string }[];
}) {
  const all = series.flatMap((s) => s.values);
  if (all.length < 2) return null;
  const low = Math.min(...all);
  const high = Math.max(...all);
  const span = high - low || 1;
  const n = Math.max(...series.map((s) => s.values.length));
  const y = (v: number) => 190 - ((v - low) / span) * 170;
  return (
    <svg
      className="tm-chart"
      viewBox="0 0 600 210"
      role="img"
      aria-label="Price history"
    >
      {[0, 0.5, 1].map((f) => (
        <g key={f}>
          <line
            className="tm-gridline"
            x1="0"
            x2="560"
            y1={y(low + f * span)}
            y2={y(low + f * span)}
          />
          <text className="tm-axis" x="566" y={y(low + f * span) + 4}>
            {(low + f * span).toFixed(2)}
          </text>
        </g>
      ))}
      {series.map((s) => (
        <polyline
          key={s.name}
          className={s.className}
          points={s.values
            .map((v, i) => `${(i / Math.max(1, n - 1)) * 560},${y(v)}`)
            .join(" ")}
        />
      ))}
    </svg>
  );
}

function CurveChart({ world }: { world: World }) {
  const c = curve(world);
  const prices = c.map((p) => p.price);
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const span = high - low || 1;
  const x = (m: number) => 30 + ((m - 1) / 11) * 520;
  const y = (v: number) => 150 - ((v - low) / span) * 120;
  return (
    <svg
      className="tm-chart"
      viewBox="0 0 600 180"
      role="img"
      aria-label="Crude futures curve"
    >
      <polyline
        className="tm-line-curve"
        points={c.map((p) => `${x(p.month)},${y(p.price)}`).join(" ")}
      />
      {c.map((p) => (
        <g key={p.month}>
          <circle className="tm-dot" cx={x(p.month)} cy={y(p.price)} r="3" />
          <text className="tm-axis" x={x(p.month) - 8} y="172">
            M{p.month}
          </text>
        </g>
      ))}
      <text className="tm-axis" x="30" y="14">
        {high.toFixed(2)}
      </text>
      <text className="tm-axis" x="30" y="160">
        {low.toFixed(2)}
      </text>
    </svg>
  );
}

const path = (ring: LonLat[]) =>
  ring
    .map(
      (p, i) =>
        `${i ? "L" : "M"}${project(p, W, H)
          .map((v) => v.toFixed(1))
          .join(",")}`,
    )
    .join("") + "Z";
const line = (points: LonLat[]) =>
  points
    .map((p) =>
      project(p, W, H)
        .map((v) => v.toFixed(1))
        .join(","),
    )
    .join(" ");

function LaneMap({ world }: { world: World }) {
  return (
    <svg
      className="tm-map"
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="Shipping lanes, chokepoints and simulated tankers"
    >
      <rect className="tm-ocean" x="0" y="0" width={W} height={H} />
      {LAND.map((ring, i) => (
        <path key={i} className="tm-land" d={path(ring)} />
      ))}
      {INLAND_SEAS.map((ring, i) => (
        <path key={i} className="tm-ocean" d={path(ring)} />
      ))}
      {LANES.map((lane) => (
        <polyline
          key={`${lane.id}-water`}
          className="tm-channel"
          points={line(lane.points)}
        />
      ))}
      {LANES.map((lane) => (
        <polyline
          key={lane.id}
          className={`tm-lane tm-lane-${lane.cargo}`}
          points={line(lane.points)}
        >
          <title>{lane.name}</title>
        </polyline>
      ))}
      {CHOKEPOINTS.map((c) => {
        const [cx, cy] = project(c.at, W, H);
        const s = severityAt(world, c.id);
        const state = s > 0.6 ? "severe" : s > 0 ? "stressed" : "calm";
        return (
          <g key={c.id}>
            <circle
              className={`tm-choke tm-choke-${state}`}
              cx={cx}
              cy={cy}
              r={s > 0 ? 7 : 5}
            >
              <title>
                {c.name}: {queueAt(world, c.id)} queued, severity{" "}
                {(s * 100).toFixed(0)}%
              </title>
            </circle>
          </g>
        );
      })}
      {world.vessels.map((v) => {
        const [cx, cy] = project(position(v), W, H);
        const state =
          v.status === "queued"
            ? "queued"
            : v.status === "underway"
              ? v.laden
                ? "laden"
                : "ballast"
              : "port";
        return (
          <circle
            key={v.id}
            className={`tm-vessel tm-vessel-${state}`}
            cx={cx}
            cy={cy}
            r="3.2"
          >
            <title>
              {v.name} · {v.kind} · {v.laden ? "laden" : "in ballast"} ·{" "}
              {v.status}
              {v.status === "underway" ? ` at ${v.speed.toFixed(1)} kn` : ""}
            </title>
          </circle>
        );
      })}
    </svg>
  );
}

const GROUPS: [Group, string][] = [
  ["energy", "Energy"],
  ["freight", "Freight"],
  ["macro", "FX and rates"],
];

function QuoteBoard({ world }: { world: World }) {
  return (
    <table className="tm-table">
      <thead>
        <tr>
          <th>Symbol</th>
          <th className="tm-num">Last</th>
          <th className="tm-num">Chg %</th>
          <th aria-label="Trend" />
        </tr>
      </thead>
      {GROUPS.map(([group, label]) => (
        <tbody key={group}>
          <tr className="tm-group">
            <th colSpan={4}>{label}</th>
          </tr>
          {Object.values(world.instruments)
            .filter((i) => i.group === group)
            .map((i) => (
              <QuoteRow key={i.symbol} i={i} />
            ))}
        </tbody>
      ))}
    </table>
  );
}

function QuoteRow({ i }: { i: Instrument }) {
  const c = change(i);
  return (
    <tr>
      <th scope="row" title={`${i.name} (${i.unit}), simulated`}>
        {i.symbol}
      </th>
      <td className="tm-num">{format(i)}</td>
      <td className={`tm-num ${tone(c.pct)}`}>{signed(c.pct)}</td>
      <td>
        <Sparkline values={i.history.slice(-96)} />
      </td>
    </tr>
  );
}

function Chokepoints({ world }: { world: World }) {
  return (
    <table className="tm-table">
      <thead>
        <tr>
          <th>Chokepoint</th>
          <th className="tm-num">Queued</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {CHOKEPOINTS.map((c) => {
          const s = severityAt(world, c.id);
          return (
            <tr key={c.id}>
              <th scope="row">{c.name}</th>
              <td className="tm-num">{queueAt(world, c.id)}</td>
              <td
                className={s > 0.6 ? "tm-down" : s > 0 ? "tm-warn" : "tm-muted"}
              >
                {s > 0.6
                  ? "Severe delays"
                  : s > 0
                    ? `Delays (${(s * 100).toFixed(0)}%)`
                    : "Normal"}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Freight({ world }: { world: World }) {
  return (
    <table className="tm-table">
      <thead>
        <tr>
          <th>Route</th>
          <th className="tm-num">Rate</th>
          <th className="tm-num">Chg %</th>
          <th className="tm-num">Ships</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(FREIGHT).map(([route, symbol]) => {
          const i = world.instruments[symbol];
          const fleet = world.vessels.filter(
            (v) => LANES.find((l) => l.id === v.lane)?.route === route,
          );
          return (
            <tr key={route}>
              <th scope="row" title={`${i.name}, ${i.unit}, simulated`}>
                {i.name}
              </th>
              <td className="tm-num">{format(i)}</td>
              <td className={`tm-num ${tone(change(i).pct)}`}>
                {signed(change(i).pct)}
              </td>
              <td className="tm-num">
                {fleet.length}
                {fleet.some((v) => v.status === "queued")
                  ? ` (${fleet.filter((v) => v.status === "queued").length} queued)`
                  : ""}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Chat({
  world,
  onSay,
}: {
  world: World;
  onSay: (text: string) => void;
}) {
  const [draft, setDraft] = useState("");
  const log = useRef<HTMLOListElement>(null);
  const count = world.chat.length;
  // Keep the newest message in view by scrolling the log itself. Scrolling the item
  // into view would also scroll the page, which jumps a phone to the chat.
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [count]);
  const send = (e: FormEvent) => {
    e.preventDefault();
    onSay(draft);
    setDraft("");
  };
  return (
    <>
      <ol className="tm-chat-log" aria-label="Desk chat messages" ref={log}>
        {world.chat.map((m, i) => (
          <li key={i} className={`tm-chat-${m.kind}`}>
            <span className="tm-time">{clock(m.t).slice(-5)}</span>{" "}
            <strong>{m.from}</strong> {m.text}
          </li>
        ))}
      </ol>
      <form className="tm-chat-form" onSubmit={send}>
        <input
          aria-label="Message the simulated desk, or type a command such as /help"
          placeholder="Message the desk or /help"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          maxLength={200}
        />
      </form>
    </>
  );
}

function News({ world }: { world: World }) {
  return (
    <ol className="tm-news">
      {world.headlines.length === 0 ? (
        <li className="tm-muted">No headlines yet.</li>
      ) : null}
      {world.headlines.map((h, i) => (
        <li key={`${h.t}-${i}`}>
          <span className="tm-time">{clock(h.t)}</span>{" "}
          <span
            className={
              h.tone === "up" ? "tm-up" : h.tone === "down" ? "tm-down" : ""
            }
            aria-hidden="true"
          >
            {h.tone === "up" ? "▲" : h.tone === "down" ? "▼" : "•"}
          </span>{" "}
          {h.text}
        </li>
      ))}
    </ol>
  );
}

/** A dense, terminal-style screen over a simulated energy and shipping market. */
export default function Terminal() {
  const [seed, setSeed] = useState(2026);
  const [seedDraft, setSeedDraft] = useState("2026");
  const { world, refresh } = useWorld(seed);
  const [focus, setFocus] = useState<string | null>(null);
  const [command, setCommand] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const run = (e: FormEvent) => {
    e.preventDefault();
    const code = command.trim().toUpperCase();
    setCommand("");
    if (!code) return;
    if (code === "HELP") {
      setNotice(
        `Functions: ${Object.keys(PANELS).join(", ")}. In the chat: ${HELP.map((h) => h.split(":")[0]).join(", ")}.`,
      );
      return;
    }
    const panel = PANELS[code];
    if (!panel) {
      setNotice(`Unknown function ${code}. Type HELP.`);
      return;
    }
    setNotice(null);
    setFocus(panel);
    document
      .getElementById(`tm-${panel}`)
      ?.scrollIntoView?.({ block: "nearest" });
  };

  const crude = world.instruments.CRUDE;
  return (
    <div className="page tm-terminal">
      <div className="tm-banner" role="note">
        {LABEL} Seed {world.seed}.
      </div>
      <div className="tm-bar">
        <strong className="tm-brand">Market terminal</strong>
        <span className="tm-clock" aria-label="Simulated clock">
          {clock(world.minute)} SIM
        </span>
        <form onSubmit={run} className="tm-command">
          <label>
            <span className="tm-muted">Function</span>
            <input
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              placeholder="CRUDE, CURVE, LANES, CHAT… or HELP"
              aria-label="Function code"
              autoFocus
            />
          </label>
        </form>
        <div className="tm-controls" role="group" aria-label="Simulation speed">
          <button
            type="button"
            className="tm-button"
            onClick={() => {
              world.paused = !world.paused;
              refresh();
            }}
          >
            {world.paused ? "Resume" : "Pause"}
          </button>
          {SPEEDS.map((s) => (
            <button
              key={s}
              type="button"
              className={`tm-button${world.speed === s ? " tm-active" : ""}`}
              aria-pressed={world.speed === s}
              title={`${(s * STEP_MINUTES) / 60} simulated hours a second`}
              onClick={() => {
                world.speed = s;
                refresh();
              }}
            >
              {s}×
            </button>
          ))}
          <form
            className="tm-seed"
            onSubmit={(e) => {
              e.preventDefault();
              const n = Number(seedDraft);
              if (Number.isInteger(n) && n >= 0 && n < 2 ** 32) setSeed(n);
            }}
          >
            <label>
              <span className="tm-muted">Seed</span>
              <input
                value={seedDraft}
                onChange={(e) => setSeedDraft(e.target.value)}
                inputMode="numeric"
              />
            </label>
            <button type="submit" className="tm-button">
              Reset
            </button>
          </form>
        </div>
      </div>
      {notice ? (
        <p className="tm-notice" role="status">
          {notice}
        </p>
      ) : null}
      <div className="tm-ticker" aria-hidden="true">
        <div className="tm-ticker-track">
          {[0, 1].map((copy) =>
            Object.values(world.instruments).map((i) => (
              <span key={`${copy}-${i.symbol}`}>
                {i.symbol} {format(i)}{" "}
                <span className={tone(change(i).pct)}>
                  {signed(change(i).pct)}%
                </span>
              </span>
            )),
          )}
        </div>
      </div>
      <div className="tm-grid">
        <Panel id="quotes" title="Quotes (simulated)" focus={focus}>
          <QuoteBoard world={world} />
        </Panel>
        <Panel
          id="map"
          title="Shipping lanes (simulated tankers)"
          focus={focus}
          extra={
            <span className="tm-legend">
              <i className="tm-key tm-vessel-laden" /> laden{" "}
              <i className="tm-key tm-vessel-ballast" /> ballast{" "}
              <i className="tm-key tm-vessel-queued" /> queued{" "}
              <i className="tm-key tm-vessel-port" /> in port
            </span>
          }
        >
          <LaneMap world={world} />
        </Panel>
        <Panel id="choke" title="Chokepoints" focus={focus}>
          <Chokepoints world={world} />
        </Panel>
        <Panel
          id="chart"
          title="Crude: light sweet and North Sea"
          focus={focus}
          extra={
            <span className="tm-muted">
              {format(crude)} {crude.unit}{" "}
              <span className={tone(change(crude).pct)}>
                {signed(change(crude).pct)}%
              </span>
            </span>
          }
        >
          <LineChart
            series={[
              { name: "CRUDE", values: crude.history, className: "tm-line-a" },
              {
                name: "NSEA",
                values: world.instruments.NSEA.history,
                className: "tm-line-b",
              },
            ]}
          />
        </Panel>
        <Panel
          id="curve"
          title="Crude futures curve"
          focus={focus}
          extra={<span className="tm-muted">{curveShape(world)}</span>}
        >
          <CurveChart world={world} />
          <p className="tm-muted tm-small">
            F(T) = S·exp((r + storage − convenience yield)·T). The convenience
            yield rises as simulated stocks fall: stocks{" "}
            {world.inventory.toFixed(1)} million barrels.
          </p>
        </Panel>
        <Panel id="freight" title="Freight" focus={focus}>
          <Freight world={world} />
        </Panel>
        <Panel id="chat" title="Desk chat (simulated)" focus={focus}>
          <Chat
            world={world}
            onSay={(text) => {
              say(world, text);
              refresh();
            }}
          />
        </Panel>
        <Panel id="news" title="Headlines (simulated)" focus={focus}>
          <News world={world} />
        </Panel>
      </div>
    </div>
  );
}
