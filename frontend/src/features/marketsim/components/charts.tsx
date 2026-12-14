// Charts for the market simulator, on recharts like the other labs. Time is
// milliseconds from the session start, shown as a session clock, never a date.
import { tooltipStyle } from "@/features/risk/components/charts";
import { simTime } from "@/features/marketsim/model/format";
import type { OverlayLine } from "@/features/marketsim/model/indicators";
import type { Bar as OhlcvBar } from "@/features/marketsim/model/orders";
import type { ReactNode } from "react";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";

export const AGENT_SERIES = Array.from(
  { length: 8 },
  (_, i) => `var(--ms-series-${i + 1})`,
);

const tick = { fill: "var(--muted)", fontSize: 11 };

function Frame({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={`ms-chart ${className}`} role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        {children as React.ReactElement}
      </ResponsiveContainer>
    </div>
  );
}

export type Shade = {
  from: number;
  to: number;
  tone: "call" | "halted" | "closed";
};

const SHADE_FILL = {
  call: "var(--ms-call)",
  halted: "var(--ms-halt)",
  closed: "var(--surface-sunken)",
};

/** The mid through the session with the trades as dots and the replay cursor. */
export function PriceChart({
  mids,
  before,
  after,
  shades,
  cursor,
  endMs,
  digits,
}: {
  mids: { time: number; mid: number | null }[];
  before: { time: number; price: number }[];
  after: { time: number; price: number }[];
  shades: Shade[];
  cursor: number;
  endMs: number;
  digits: number;
}) {
  const price = (v: number) => v.toFixed(digits);
  return (
    <Frame label="Simulated mid price and trades through the session">
      <ComposedChart
        data={mids}
        margin={{ top: 8, right: 16, bottom: 4, left: 4 }}
      >
        <CartesianGrid
          stroke="var(--ms-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="time"
          type="number"
          domain={[0, endMs]}
          tick={tick}
          tickFormatter={(v: number) => simTime(v)}
          tickLine={false}
          minTickGap={40}
        />
        <YAxis
          tick={tick}
          width={64}
          tickFormatter={price}
          tickLine={false}
          axisLine={false}
          domain={["auto", "auto"]}
        />
        {shades.map((shade, i) => (
          <ReferenceArea
            key={i}
            x1={shade.from}
            x2={shade.to}
            fill={SHADE_FILL[shade.tone]}
            fillOpacity={0.9}
            ifOverflow="hidden"
          />
        ))}
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) => simTime(Number(v), true)}
          formatter={(value, name) => [price(Number(value)), name]}
        />
        <Legend
          wrapperStyle={{ fontSize: 12 }}
          formatter={(value) => (
            <span style={{ color: "var(--secondary)" }}>{value}</span>
          )}
        />
        <ZAxis range={[10, 10]} />
        <Scatter
          data={after}
          dataKey="price"
          name="Later trades"
          fill="var(--border-strong)"
          fillOpacity={0.6}
          isAnimationActive={false}
        />
        <Scatter
          data={before}
          dataKey="price"
          name="Trades to the cursor"
          fill="var(--ms-series-2)"
          fillOpacity={0.55}
          isAnimationActive={false}
        />
        <Line
          type="stepAfter"
          dataKey="mid"
          name="Mid"
          stroke="var(--ms-series-1)"
          strokeWidth={2}
          dot={false}
          connectNulls={false}
          isAnimationActive={false}
        />
        <ReferenceLine x={cursor} stroke="var(--text)" strokeWidth={1.5} />
      </ComposedChart>
    </Frame>
  );
}

export type AgentLine = { key: string; name: string; color: string };

/** One value per agent through the session, with the replay cursor. */
export function AgentLines({
  data,
  lines,
  label,
  cursor,
  endMs,
  format,
}: {
  data: Record<string, number>[];
  lines: AgentLine[];
  label: string;
  cursor: number;
  endMs: number;
  format: (v: number) => string;
}) {
  return (
    <Frame label={label} className="short">
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 4 }}>
        <CartesianGrid
          stroke="var(--ms-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="time"
          type="number"
          domain={[0, endMs]}
          tick={tick}
          tickFormatter={(v: number) => simTime(v)}
          tickLine={false}
          minTickGap={40}
        />
        <YAxis
          tick={tick}
          width={64}
          tickFormatter={format}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) => simTime(Number(v))}
          formatter={(value, name) => [format(Number(value)), name]}
        />
        <ReferenceLine y={0} stroke="var(--border-strong)" />
        <ReferenceLine x={cursor} stroke="var(--text)" strokeWidth={1.5} />
        {lines.map((line) => (
          <Line
            key={line.key}
            type="stepAfter"
            dataKey={line.key}
            name={line.name}
            stroke={line.color}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </Frame>
  );
}

/** The square-root reference curve with each execution's slippage as a dot. */
export function ImpactChart({
  curve,
  points,
}: {
  curve: { participation: number; cost_bps: number }[];
  points: { participation: number; slippage: number; name: string }[];
}) {
  const pct = (v: number) => `${(v * 100).toFixed(v < 0.01 ? 1 : 0)}%`;
  return (
    <Frame
      label="Square-root reference cost against participation, with each execution's slippage"
      className="short"
    >
      <ComposedChart
        data={curve}
        margin={{ top: 8, right: 16, bottom: 4, left: 4 }}
      >
        <CartesianGrid
          stroke="var(--ms-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="participation"
          type="number"
          scale="linear"
          domain={[0, "dataMax"]}
          tick={tick}
          tickFormatter={pct}
          tickLine={false}
        />
        <YAxis
          tick={tick}
          width={56}
          tickFormatter={(v: number) => `${v.toFixed(0)} bp`}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) => `participation ${pct(Number(v))}`}
          formatter={(value, name) => [`${Number(value).toFixed(2)} bp`, name]}
        />
        <Legend
          wrapperStyle={{ fontSize: 12 }}
          formatter={(value) => (
            <span style={{ color: "var(--secondary)" }}>{value}</span>
          )}
        />
        <ReferenceLine y={0} stroke="var(--border-strong)" />
        <Line
          type="monotone"
          dataKey="cost_bps"
          name="Square-root reference"
          stroke="var(--ms-series-1)"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
        <ZAxis range={[64, 64]} />
        <Scatter
          data={points}
          dataKey="slippage"
          name="Execution slippage"
          fill="var(--ms-series-2)"
          isAnimationActive={false}
        />
      </ComposedChart>
    </Frame>
  );
}

type CandleRow = OhlcvBar & {
  range: [number, number];
  later: boolean;
  [overlay: string]: unknown;
};

/** One candle drawn in the box recharts gives a [low, high] range bar: the wick is
 * the box's height, the body is open to close within it. */
function Candle(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  payload?: CandleRow;
}) {
  const { x = 0, y = 0, width = 0, height = 0, payload } = props;
  if (!payload) return null;
  const { open, close, high, low, later } = payload;
  const top = Math.min(y, y + height);
  const tall = Math.abs(height);
  const at = (value: number) =>
    high > low ? top + ((high - value) / (high - low)) * tall : top;
  const up = close >= open;
  const color = later
    ? "var(--border-strong)"
    : up
      ? "var(--positive)"
      : "var(--negative)";
  const middle = x + width / 2;
  const bodyTop = at(Math.max(open, close));
  const bodyBottom = at(Math.min(open, close));
  return (
    <g>
      <line
        x1={middle}
        x2={middle}
        y1={top}
        y2={top + tall}
        stroke={color}
        strokeWidth={1}
      />
      <rect
        x={x + width * 0.15}
        width={Math.max(1, width * 0.7)}
        y={bodyTop}
        height={Math.max(1, bodyBottom - bodyTop)}
        fill={color}
      />
    </g>
  );
}

/** OHLC candles from the tape with volume beneath, bars after the cursor greyed. */
export function CandleChart({
  bars,
  scale,
  cursor,
  intervalMs,
  digits,
  overlays = [],
}: {
  bars: OhlcvBar[];
  scale: number;
  cursor: number;
  intervalMs: number;
  digits: number;
  /** Indicator lines over the candles, in ticks like the bars. */
  overlays?: OverlayLine[];
}) {
  const rows: CandleRow[] = bars.map((bar, i) => ({
    ...bar,
    open: bar.open / scale,
    high: bar.high / scale,
    low: bar.low / scale,
    close: bar.close / scale,
    range: [bar.low / scale, bar.high / scale],
    later: bar.time > cursor,
    ...Object.fromEntries(
      overlays.map((line) => {
        const value = line.values[i];
        return [line.key, value == null ? null : value / scale];
      }),
    ),
  }));
  const names = new Set(overlays.map((line) => line.name));
  const volume = Math.max(1, ...bars.map((bar) => bar.volume));
  const price = (v: number) => v.toFixed(digits);
  const current = Math.floor(cursor / intervalMs) * intervalMs;
  return (
    <Frame label="Simulated price candles and volume from the trade tape">
      <ComposedChart
        data={rows}
        margin={{ top: 8, right: 16, bottom: 4, left: 4 }}
        barCategoryGap={1}
      >
        <CartesianGrid
          stroke="var(--ms-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="time"
          tick={tick}
          tickFormatter={(v: number) => simTime(v)}
          tickLine={false}
          minTickGap={40}
        />
        <YAxis
          yAxisId="price"
          tick={tick}
          width={64}
          tickFormatter={price}
          tickLine={false}
          axisLine={false}
          domain={["auto", "auto"]}
        />
        {/* Volume on its own scale, four times the largest bar, so it stays low. */}
        <YAxis yAxisId="volume" hide domain={[0, volume * 4]} />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) =>
            `${simTime(Number(v))} +${simTime(intervalMs)}`
          }
          formatter={(value, name, item) => {
            const row = (item as { payload?: CandleRow }).payload;
            if (name === "Volume") return [String(value), name];
            if (names.has(String(name))) {
              return [value == null ? "—" : price(Number(value)), String(name)];
            }
            return row
              ? [
                  `O ${price(row.open)} H ${price(row.high)} L ${price(row.low)} C ${price(row.close)}`,
                  "Price",
                ]
              : [String(value), String(name)];
          }}
        />
        <Bar
          yAxisId="volume"
          dataKey="volume"
          name="Volume"
          fill="var(--ms-series-1)"
          fillOpacity={0.25}
          isAnimationActive={false}
        />
        <Bar
          yAxisId="price"
          dataKey="range"
          name="Price"
          shape={<Candle />}
          isAnimationActive={false}
        />
        {overlays.map((line) => (
          <Line
            key={line.key}
            yAxisId="price"
            dataKey={line.key}
            name={line.name}
            stroke={line.color}
            strokeWidth={1.5}
            strokeDasharray={line.dashed ? "4 3" : undefined}
            dot={false}
            connectNulls={false}
            isAnimationActive={false}
          />
        ))}
        {overlays.length ? <Legend wrapperStyle={{ fontSize: 11 }} /> : null}
        {rows.some((row) => row.time === current) ? (
          <ReferenceLine
            yAxisId="price"
            x={current}
            stroke="var(--text)"
            strokeWidth={1.5}
          />
        ) : null}
      </ComposedChart>
    </Frame>
  );
}

/** OFI per measured bar, with the bar's mid change in ticks on the right axis. */
export function OfiChart({
  points,
}: {
  points: { time: number; ofi: number; change: number | null }[];
}) {
  return (
    <Frame
      label="Simulated order-flow imbalance per bar, with the mid change in ticks"
      className="short"
    >
      <ComposedChart
        data={points}
        margin={{ top: 8, right: 8, bottom: 4, left: 4 }}
      >
        <CartesianGrid
          stroke="var(--ms-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="time"
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={tick}
          tickFormatter={(v: number) => simTime(v)}
          tickLine={false}
        />
        <YAxis
          yAxisId="ofi"
          tick={tick}
          width={56}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          yAxisId="ticks"
          orientation="right"
          tick={tick}
          width={40}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) => `bar to T+${simTime(Number(v))}`}
          formatter={(value, name) => [
            value === null ? "—" : Number(value).toLocaleString("en-US"),
            name,
          ]}
        />
        <Legend
          wrapperStyle={{ fontSize: 12 }}
          formatter={(value) => (
            <span style={{ color: "var(--secondary)" }}>{value}</span>
          )}
        />
        <ReferenceLine yAxisId="ofi" y={0} stroke="var(--border-strong)" />
        <Bar
          yAxisId="ofi"
          dataKey="ofi"
          name="OFI (shares)"
          fill="var(--ms-series-1)"
          isAnimationActive={false}
        />
        <Line
          yAxisId="ticks"
          type="linear"
          dataKey="change"
          name="Mid change (ticks)"
          stroke="var(--ms-series-2)"
          strokeWidth={1.25}
          dot={false}
          connectNulls={false}
          isAnimationActive={false}
        />
      </ComposedChart>
    </Frame>
  );
}

/** Mid change against OFI, one dot per bar, with the least-squares line. */
export function OfiScatter({
  points,
  line,
  xLabel,
}: {
  points: { x: number; y: number }[];
  line: { x: number; y: number }[];
  xLabel: string;
}) {
  return (
    <Frame
      label={`Simulated mid change in ticks against ${xLabel}, with the fitted line`}
      className="short"
    >
      <ComposedChart
        data={line}
        margin={{ top: 8, right: 16, bottom: 4, left: 4 }}
      >
        <CartesianGrid stroke="var(--ms-grid)" strokeDasharray="2 4" />
        <XAxis
          dataKey="x"
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={tick}
          tickLine={false}
          tickFormatter={(v: number) => Number(v.toPrecision(3)).toString()}
        />
        <YAxis
          tick={tick}
          width={44}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) => Number(v.toPrecision(3)).toString()}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(v) =>
            `${xLabel} ${Number(Number(v).toPrecision(4))}`
          }
          formatter={(value, name) => [
            `${Number(Number(value).toPrecision(4))} ticks`,
            name,
          ]}
        />
        <ReferenceLine y={0} stroke="var(--border-strong)" />
        <ReferenceLine x={0} stroke="var(--border-strong)" />
        <ZAxis range={[14, 14]} />
        <Scatter
          data={points}
          dataKey="y"
          name="Bar"
          fill="var(--ms-series-1)"
          fillOpacity={0.45}
          isAnimationActive={false}
        />
        <Line
          type="linear"
          dataKey="y"
          name="Least squares"
          stroke="var(--ms-series-2)"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
      </ComposedChart>
    </Frame>
  );
}
