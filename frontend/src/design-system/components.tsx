import type { ReactNode } from "react";
import { useId, useState } from "react";
import { HelpCircle } from "lucide-react";

/**
 * The primitives that did not exist yet.
 *
 * Everything here draws its colour, type and spacing from tokens.css. Nothing
 * here states a colour of its own, because a component that carries its own
 * palette is how the product drifted into looking like several products.
 *
 * The dialog, empty state, loading state and external link already existed in
 * shared/components/ui.tsx and are re-exported from the barrel rather than
 * written again.
 */

/* ---- Button ---------------------------------------------------------- */

export type ButtonTone = "primary" | "secondary" | "ghost" | "danger";

export function Button({
  tone = "secondary",
  size = "md",
  fullWidth = false,
  icon,
  children,
  className = "",
  ...rest
}: {
  tone?: ButtonTone;
  size?: "sm" | "md";
  fullWidth?: boolean;
  icon?: ReactNode;
  children?: ReactNode;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const classes = [
    "button",
    tone,
    size === "sm" ? "small" : "",
    fullWidth ? "full-width" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <button type="button" {...rest} className={classes}>
      {icon}
      {children}
    </button>
  );
}

/* ---- PageHeader -------------------------------------------------------- */

/**
 * The top of a page: an optional eyebrow, the title, a sentence saying what
 * the page is for, and the page's actions on the right (§5.1).
 *
 * One component so that every page puts its title and its actions in the same
 * place. Pages used to each build their own title row.
 */
export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow?: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
}) {
  // Deliberately the same classes every other page already writes by hand,
  // rather than a parallel `ds-page-*` set. Two header systems that look
  // nearly alike is worse than one, and a page that adopts this component
  // must not shift by a few pixels for having done so.
  return (
    <>
      {eyebrow ? <div className="page-eyebrow">{eyebrow}</div> : null}
      <div className="page-title-row">
        <div>
          <h1>{title}</h1>
          {subtitle ? <p className="page-subtitle">{subtitle}</p> : null}
        </div>
        {actions ? <div>{actions}</div> : null}
      </div>
    </>
  );
}

/* ---- Section ----------------------------------------------------------- */

/** A titled block within a page, with an optional action on the right. */
export function Section({
  title,
  description,
  action,
  children,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="ds-section">
      <div className="ds-section-heading">
        <div>
          <h2>{title}</h2>
          {description ? <p>{description}</p> : null}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

/* ---- StatusBadge ------------------------------------------------------ */

export type StatusTone =
  | "neutral"
  | "positive"
  | "negative"
  | "warning"
  | "info";

/**
 * A status is never communicated by colour alone (§11): the badge always
 * carries its own words, and callers pass a symbol where one helps.
 */
export function StatusBadge({
  tone = "neutral",
  symbol,
  children,
}: {
  tone?: StatusTone;
  symbol?: ReactNode;
  children: ReactNode;
}) {
  return (
    <span className={`ds-badge ds-badge-${tone}`}>
      {symbol ? (
        <span aria-hidden="true" className="ds-badge-symbol">
          {symbol}
        </span>
      ) : null}
      {children}
    </span>
  );
}

/* ---- Metric ----------------------------------------------------------- */

/**
 * One financial figure with its label, an optional change, and an optional
 * explanation of what it means (§6.6: every metric gets a short explanation).
 *
 * `value` is pre-formatted by the caller, because formatting is a financial
 * decision — how many decimals, which currency — not a presentational one.
 * An undefined value renders as an em dash and never as zero (§9).
 */
export function Metric({
  label,
  value,
  change,
  changeDirection,
  help,
  hint,
}: {
  label: string;
  value: string | null | undefined;
  change?: string | null;
  changeDirection?: "up" | "down" | "flat";
  help?: string;
  hint?: string;
}) {
  const direction =
    changeDirection ?? (change?.startsWith("-") ? "down" : change ? "up" : "flat");
  return (
    <div className="ds-metric">
      <span className="ds-metric-label">
        {label}
        {help ? <HelpTip label={`What ${label} means`} text={help} /> : null}
      </span>
      <strong className="ds-metric-value num">
        {value === null || value === undefined || value === "" ? "—" : value}
      </strong>
      {change ? (
        <span className={`ds-metric-change ds-${direction} num`}>
          <span aria-hidden="true">
            {direction === "up" ? "▲" : direction === "down" ? "▼" : "■"}
          </span>{" "}
          {change}
        </span>
      ) : null}
      {hint ? <span className="ds-metric-hint">{hint}</span> : null}
    </div>
  );
}

/* ---- HelpTip ---------------------------------------------------------- */

/**
 * Contextual help for financial terminology (§6.4). It is a real button, so it
 * is reachable by keyboard and announced to a screen reader, and the
 * explanation is in the document rather than in a title attribute.
 */
export function HelpTip({ label, text }: { label: string; text: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <span className="ds-help">
      <button
        type="button"
        className="ds-help-button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
        onBlur={() => setOpen(false)}
      >
        <HelpCircle size={14} aria-hidden="true" />
      </button>
      <span id={id} role="note" hidden={!open} className="ds-help-bubble">
        {text}
      </span>
    </span>
  );
}

/* ---- Field ------------------------------------------------------------ */

/** A labelled control with hint and inline, field-level error text (§12). */
export function Field({
  label,
  hint,
  error,
  required,
  help,
  children,
}: {
  label: string;
  hint?: string;
  error?: string | null;
  required?: boolean;
  help?: string;
  children: (props: {
    id: string;
    "aria-describedby": string | undefined;
    "aria-invalid": boolean | undefined;
    required: boolean | undefined;
  }) => ReactNode;
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy =
    [error ? errorId : null, hint ? hintId : null].filter(Boolean).join(" ") ||
    undefined;
  return (
    <div className={`ds-field${error ? " ds-field-invalid" : ""}`}>
      <label htmlFor={id}>
        {label}
        {required ? (
          <span className="ds-required" aria-hidden="true">
            {" "}
            *
          </span>
        ) : null}
        {help ? <HelpTip label={`What ${label} means`} text={help} /> : null}
      </label>
      {children({
        id,
        "aria-describedby": describedBy,
        "aria-invalid": error ? true : undefined,
        required: required || undefined,
      })}
      {hint && !error ? (
        <span id={hintId} className="ds-field-hint">
          {hint}
        </span>
      ) : null}
      {error ? (
        <span id={errorId} className="ds-field-error" role="alert">
          {error}
        </span>
      ) : null}
    </div>
  );
}

/* ---- Financial formatting (§9) ---------------------------------------- */

/**
 * Shared formatters, so a figure looks the same wherever it appears.
 *
 * Null and undefined are never rendered as zero. A missing value is an em
 * dash; a ratio that is undefined rather than missing is "N/A".
 */
export const format = {
  currency(value: number | null | undefined, currency = "USD"): string {
    if (value === null || value === undefined || !Number.isFinite(value))
      return "—";
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value);
  },
  percent(value: number | null | undefined, decimals = 2): string {
    if (value === null || value === undefined || !Number.isFinite(value))
      return "—";
    const body = `${Math.abs(value).toFixed(decimals)}%`;
    if (value > 0) return `+${body}`;
    if (value < 0) return `-${body}`;
    return body;
  },
  shares(value: number | null | undefined): string {
    if (value === null || value === undefined || !Number.isFinite(value))
      return "—";
    return new Intl.NumberFormat("en-US").format(value);
  },
  /** A ratio the maths does not define, such as a Sharpe with no variance. */
  ratio(value: number | null | undefined, decimals = 2): string {
    if (value === null || value === undefined) return "—";
    if (!Number.isFinite(value)) return "N/A";
    return value.toFixed(decimals);
  },
};
