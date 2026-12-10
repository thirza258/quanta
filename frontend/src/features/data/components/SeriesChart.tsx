import type { Bar } from "@/features/data/model/types";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type Point = { time: string; close: number; compare?: number };

/** Closes per session; an optional second series (e.g. raw) in context grey. */
export function SeriesChart({
  bars,
  compare,
  label,
  compareLabel,
}: {
  bars: Bar[];
  compare?: Bar[] | null;
  label: string;
  compareLabel?: string;
}) {
  const byTime = new Map((compare ?? []).map((bar) => [bar.time, bar.close]));
  const points: Point[] = bars.map((bar) => ({
    time: bar.time,
    close: bar.close,
    ...(byTime.has(bar.time) ? { compare: byTime.get(bar.time) } : {}),
  }));
  const tick = { fill: "var(--muted)", fontSize: 11 };
  return (
    <div
      className="dl-chart"
      role="img"
      aria-label={`${label}: ${bars.length} sessions`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={points}
          margin={{ top: 8, right: 12, bottom: 4, left: 4 }}
        >
          <CartesianGrid
            stroke="var(--dl-grid)"
            strokeDasharray="2 4"
            vertical={false}
          />
          <XAxis dataKey="time" tick={tick} minTickGap={48} tickLine={false} />
          <YAxis
            tick={tick}
            width={64}
            domain={["auto", "auto"]}
            tickFormatter={(v: number) => v.toFixed(2)}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            contentStyle={{
              background: "var(--surface-raised)",
              border: "1px solid var(--border-strong)",
              borderRadius: 5,
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--text)" }}
            formatter={(value, name) => [
              Number(value).toFixed(4),
              name === "close" ? label : (compareLabel ?? "Compare"),
            ]}
          />
          {compare ? (
            <Line
              type="linear"
              dataKey="compare"
              stroke="var(--dl-context)"
              strokeWidth={1.25}
              dot={false}
              isAnimationActive={false}
            />
          ) : null}
          <Line
            type="linear"
            dataKey="close"
            stroke="var(--dl-line)"
            strokeWidth={1.75}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
