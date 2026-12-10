import { StatusBadge } from "@/design-system";
import { NATURE_LABEL } from "@/features/risk/model/export";
import { varDisplay } from "@/features/risk/model/format";
import type { Labelled } from "@/features/risk/model/types";
import type { ReactNode } from "react";

/**
 * The label every risk view carries (PRD §12.3): results are simulated or
 * hypothetical, never actual performance.
 */
export function NatureNotice({ detail }: { detail?: ReactNode }) {
  return (
    <div className="rl-nature" role="note">
      <StatusBadge tone="warning" symbol="◇">
        {NATURE_LABEL}
      </StatusBadge>
      <span>
        {detail ??
          "Risk figures are computed from stated inputs and models: not actual performance, not a forecast and not investment advice. Scenarios are hypothetical; no historical scenario is offered without validated historical data."}
      </span>
    </div>
  );
}

/** What a portfolio's data is: synthetic, or entered by its owner and unverified. */
export function DataLabel({ item }: { item: Labelled }) {
  return (
    <span title={item.label} aria-label={item.label}>
      <StatusBadge
        tone={item.synthetic ? "warning" : "info"}
        symbol={item.synthetic ? "◇" : "↥"}
      >
        {item.synthetic
          ? "Synthetic — not historical"
          : "Owner-supplied — unverified"}
      </StatusBadge>
    </span>
  );
}

export function Kpi({
  label,
  value,
  hint,
  className,
  title,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <div className="rl-kpi" title={title}>
      <span>{label}</span>
      <strong className={className}>{value}</strong>
      {hint ? <small>{hint}</small> : null}
    </div>
  );
}

/**
 * VaR or ES as a fraction of NAV with the lab's sign: positive is a loss. A
 * negative figure is a gain and says so in words, not by colour alone.
 */
export function VarFigure({ value }: { value: number | null | undefined }) {
  const shown = varDisplay(value);
  return (
    <span
      className={`rl-figure ${shown.kind === "gain" ? "rl-gain" : ""}`}
      title={shown.title}
    >
      {shown.text}
      {shown.kind === "gain" ? " (gain)" : ""}
    </span>
  );
}

/** A section the report did not compute, with the reason the server gave. */
export function NotComputed({
  section,
  name,
  hint,
}: {
  section: { status?: string; reason?: string } | null | undefined;
  name: string;
  hint?: ReactNode;
}) {
  const status = section?.status ?? "not requested";
  return (
    <div className="dl-notice info" role="status">
      <div>
        <strong>
          {name}: {status}.
        </strong>{" "}
        {section?.reason ?? ""} {hint}
      </div>
    </div>
  );
}

export function Notes({
  title,
  items,
}: {
  title: string;
  items: string[] | null | undefined;
}) {
  if (!items?.length) return null;
  return (
    <section className="dl-panel">
      <h2>{title}</h2>
      <ul className="rl-list">
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

const humanKey = (key: string) =>
  key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");

/** Methodology, provenance or configuration as nested definition lists. */
export function Tree({ value, depth = 0 }: { value: unknown; depth?: number }) {
  if (value === null || value === undefined) return <em>none</em>;
  if (Array.isArray(value)) {
    if (!value.length) return <em>none</em>;
    if (value.every((item) => typeof item !== "object" || item === null))
      return <span>{value.map(String).join(", ")}</span>;
    return (
      <ul>
        {value.map((item, index) => (
          <li key={index}>
            <Tree value={item} depth={depth + 1} />
          </li>
        ))}
      </ul>
    );
  }
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (!entries.length) return <em>none</em>;
    return (
      <dl>
        {entries.map(([key, item]) => (
          <div key={key} style={{ display: "contents" }}>
            <dt>{humanKey(key)}</dt>
            <dd>
              <Tree value={item} depth={depth + 1} />
            </dd>
          </div>
        ))}
      </dl>
    );
  }
  return <span>{String(value)}</span>;
}
