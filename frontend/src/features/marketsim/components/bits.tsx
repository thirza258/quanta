import { StatusBadge } from "@/design-system";
import { describeCode } from "@/features/marketsim/model/codes";
import type { Refusal } from "@/features/marketsim/model/types";
import { useEffect, useState } from "react";

export const SIMULATED_LABEL =
  "Simulated — not market data, not actual performance";

/** The label every market-simulator view carries (PRD §12.3). */
export function SimulatedNotice({ label }: { label?: string | null }) {
  return (
    <div className="ms-label" role="note">
      <StatusBadge tone="warning" symbol="◇">
        {SIMULATED_LABEL}
      </StatusBadge>
      <span>
        {label ||
          "Simulated market: synthetic agents trading on a simulated order book. Not market data, not a forecast and not actual performance."}
      </span>
    </div>
  );
}

/** A refusal with its code shown, never only as a sentence. */
export function RefusalBox({
  refusal,
  codes,
  note,
}: {
  refusal: Refusal;
  codes: Record<string, number>;
  note?: string;
}) {
  const info = describeCode(refusal.code, codes);
  return (
    <div className="ms-refusal" role="alert">
      <span className="ms-code" title={info.meaning}>
        {refusal.reason} {refusal.code}
      </span>
      <span>
        {refusal.message}
        {note ? <span className="dl-muted"> {note}</span> : null}
      </span>
    </div>
  );
}

/**
 * A number field that keeps what is being typed ("-", "1e") until it is a
 * number. A nullable field sends null when it is cleared.
 */
export function NumInput({
  value,
  onChange,
  nullable = false,
  placeholder,
  id,
  ...rest
}: {
  value: number | null | undefined;
  onChange: (value: number | null) => void;
  nullable?: boolean;
  placeholder?: string;
  id?: string;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "value" | "onChange">) {
  const [text, setText] = useState(
    value === null || value === undefined ? "" : String(value),
  );
  useEffect(() => {
    setText((current) =>
      Number(current) === value && current.trim() !== ""
        ? current
        : value === null || value === undefined
          ? ""
          : String(value),
    );
  }, [value]);
  return (
    <input
      {...rest}
      id={id}
      type="text"
      inputMode="decimal"
      value={text}
      placeholder={placeholder ?? (nullable ? "none" : undefined)}
      onChange={(e) => {
        const next = e.target.value;
        setText(next);
        if (next.trim() === "") {
          if (nullable) onChange(null);
          return;
        }
        const parsed = Number(next);
        if (Number.isFinite(parsed)) onChange(parsed);
      }}
    />
  );
}
