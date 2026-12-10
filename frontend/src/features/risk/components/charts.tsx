// Charts for the risk lab, on recharts like the other labs. Colours are CSS
// variables set on `.rl`, so both themes follow the toggle.
import type { TailBin } from "@/features/risk/model/distribution";
import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export const SERIES = Array.from(
  { length: 8 },
  (_, i) => `var(--rl-series-${i + 1})`,
);

const tick = { fill: "var(--muted)", fontSize: 11 };
export const tooltipStyle = {
  contentStyle: {
    background: "var(--surface-raised)",
    border: "1px solid var(--border-strong)",
    borderRadius: 5,
    fontSize: 12,
    color: "var(--text)",
  },
  labelStyle: { color: "var(--text)" },
  itemStyle: { color: "var(--text)" },
};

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
    <div className={`rl-chart ${className}`} role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        {children as React.ReactElement}
      </ResponsiveContainer>
    </div>
  );
}

export type BarRow = {
  name: string;
  value: number;
  tone?: "neg" | "pos" | "muted";
};

/** Horizontal bars, one per row, with a zero line; negatives in the loss colour. */
export function HBars({
  rows,
  label,
  format,
  className,
  valueName = "Value",
}: {
  rows: BarRow[];
  label: string;
  format: (value: number) => string;
  className?: string;
  valueName?: string;
}) {
  const width = Math.min(
    200,
    Math.max(70, ...rows.map((row) => row.name.length * 7.4 + 14)),
  );
  return (
    <Frame label={label} className={className}>
      <BarChart
        data={rows}
        layout="vertical"
        margin={{ top: 4, right: 16, bottom: 4, left: 4 }}
        barCategoryGap={4}
      >
        <CartesianGrid
          stroke="var(--rl-grid)"
          strokeDasharray="2 4"
          horizontal={false}
        />
        <XAxis
          type="number"
          tick={tick}
          tickFormatter={format}
          tickLine={false}
        />
        <YAxis
          type="category"
          dataKey="name"
          tick={tick}
          width={width}
          tickLine={false}
          axisLine={false}
          interval={0}
        />
        <ReferenceLine x={0} stroke="var(--border-strong)" />
        <Tooltip
          {...tooltipStyle}
          cursor={{ fill: "var(--hover)" }}
          formatter={(value) => [format(Number(value)), valueName]}
        />
        <Bar dataKey="value" isAnimationActive={false} radius={[0, 4, 4, 0]}>
          {rows.map((row) => (
            <Cell
              key={row.name}
              fill={
                row.tone === "neg" || (row.tone === undefined && row.value < 0)
                  ? "var(--negative)"
                  : row.tone === "muted"
                    ? "var(--rl-muted-fill)"
                    : "var(--rl-series-1)"
              }
            />
          ))}
        </Bar>
      </BarChart>
    </Frame>
  );
}

/** A distribution as bins; tail bins (at or beyond the VaR) in the loss colour. */
export function Histogram({
  bins,
  label,
  format,
  threshold,
  thresholdLabel,
}: {
  bins: TailBin[];
  label: string;
  format: (value: number) => string;
  threshold?: number | null;
  thresholdLabel?: string;
}) {
  const data = bins.map((bin) => ({ ...bin, percent: bin.share * 100 }));
  return (
    <Frame label={label} className="tall">
      <BarChart
        data={data}
        margin={{ top: 16, right: 12, bottom: 4, left: 4 }}
        barCategoryGap={1}
      >
        <CartesianGrid
          stroke="var(--rl-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey="mid"
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={tick}
          tickFormatter={format}
          tickLine={false}
          scale="linear"
        />
        <YAxis
          tick={tick}
          width={44}
          tickFormatter={(v: number) => `${v.toFixed(0)}%`}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip
          {...tooltipStyle}
          cursor={{ fill: "var(--hover)" }}
          labelFormatter={(_, payload) => {
            const bin = payload?.[0]?.payload as TailBin | undefined;
            return bin ? `${format(bin.from)} to ${format(bin.to)}` : "";
          }}
          formatter={(value, _name, item) => [
            `${Number(value).toFixed(2)}% of paths (${(item.payload as TailBin).count})`,
            (item.payload as TailBin).tail ? "Tail" : "Share",
          ]}
        />
        <Bar dataKey="percent" isAnimationActive={false} radius={[3, 3, 0, 0]}>
          {data.map((bin) => (
            <Cell
              key={bin.mid}
              fill={bin.tail ? "var(--negative)" : "var(--rl-series-1)"}
            />
          ))}
        </Bar>
        {threshold !== null && threshold !== undefined ? (
          <ReferenceLine
            x={threshold}
            stroke="var(--text)"
            strokeDasharray="4 3"
            label={{
              value: thresholdLabel ?? "",
              position: "top",
              fill: "var(--secondary)",
              fontSize: 11,
            }}
          />
        ) : null}
      </BarChart>
    </Frame>
  );
}

export type LineSeries = {
  key: string;
  name: string;
  color: string;
  dashed?: boolean;
};

export function Lines({
  data,
  xKey,
  series,
  label,
  xFormat,
  yFormat,
  className,
  reference,
}: {
  data: Record<string, number | string | null>[];
  xKey: string;
  series: LineSeries[];
  label: string;
  xFormat: (value: number) => string;
  yFormat: (value: number) => string;
  className?: string;
  reference?: { y?: number; x?: number; label?: string };
}) {
  return (
    <Frame label={label} className={className}>
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 4 }}>
        <CartesianGrid
          stroke="var(--rl-grid)"
          strokeDasharray="2 4"
          vertical={false}
        />
        <XAxis
          dataKey={xKey}
          type="number"
          domain={["dataMin", "dataMax"]}
          tick={tick}
          tickFormatter={xFormat}
          tickLine={false}
          minTickGap={32}
        />
        <YAxis
          tick={tick}
          width={72}
          tickFormatter={yFormat}
          tickLine={false}
          axisLine={false}
          domain={["auto", "auto"]}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(value) => xFormat(Number(value))}
          formatter={(value, name) => [yFormat(Number(value)), name]}
        />
        {series.length > 1 ? (
          <Legend
            wrapperStyle={{ fontSize: 12 }}
            formatter={(value) => (
              <span style={{ color: "var(--secondary)" }}>{value}</span>
            )}
          />
        ) : null}
        {reference?.y !== undefined ? (
          <ReferenceLine y={reference.y} stroke="var(--border-strong)" />
        ) : null}
        {series.map((line) => (
          <Line
            key={line.key}
            type="linear"
            dataKey={line.key}
            name={line.name}
            stroke={line.color}
            strokeWidth={2}
            strokeDasharray={line.dashed ? "5 4" : undefined}
            dot={false}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </Frame>
  );
}
