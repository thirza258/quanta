// Two panes side by side with a handle between them (PRD §11.3). Drag the handle, or
// focus it and use the arrow keys (Shift for bigger steps); Home returns to the
// page's default. Below the stacking width the panes stack and the handle is hidden.
import type {
  CSSProperties,
  KeyboardEvent,
  PointerEvent,
  ReactNode,
} from "react";
import { useRef } from "react";

import {
  SPLIT_MAX,
  SPLIT_MIN,
  clampSplit,
} from "@/features/labs/layout/layoutStore";
import "@/features/labs/layout/lab-layout.css";

export function ResizableSplit({
  label,
  share,
  defaultShare,
  onChange,
  start,
  end,
  stackBelow = 1024,
  min = SPLIT_MIN,
  max = SPLIT_MAX,
}: {
  /** What the handle resizes, for its accessible name ("Editor width"). */
  label: string;
  /** The first pane's share of the width, or undefined for the default. */
  share: number | undefined;
  defaultShare: number;
  /** A new share, or null to return to the default. */
  onChange: (share: number | null) => void;
  start: ReactNode;
  end: ReactNode;
  /** The width in px below which the panes stack (1024 or 1100). */
  stackBelow?: 1024 | 1100;
  min?: number;
  max?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const value = clampSplit(share ?? defaultShare, min, max);

  function drag(event: PointerEvent<HTMLDivElement>) {
    const rect = box.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0) return;
    event.preventDefault();
    const handle = event.currentTarget;
    handle.setPointerCapture(event.pointerId);
    const move = (next: globalThis.PointerEvent) =>
      onChange(clampSplit((next.clientX - rect.left) / rect.width, min, max));
    const stop = () => {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", stop);
      handle.removeEventListener("pointercancel", stop);
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", stop);
    handle.addEventListener("pointercancel", stop);
  }

  function keys(event: KeyboardEvent<HTMLDivElement>) {
    const step = event.shiftKey ? 0.1 : 0.02;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      const delta = event.key === "ArrowLeft" ? -step : step;
      onChange(clampSplit(value + delta, min, max));
    } else if (event.key === "Home") {
      event.preventDefault();
      onChange(null);
    }
  }

  const style = {
    "--lab-start": `${value}fr`,
    "--lab-end": `${1 - value}fr`,
  } as CSSProperties;
  return (
    <div
      ref={box}
      className={`lab-split${stackBelow === 1100 ? " lab-split-wide" : ""}`}
      style={style}
    >
      <div className="lab-split-pane">{start}</div>
      <div
        className="lab-split-handle"
        role="separator"
        aria-orientation="vertical"
        aria-label={label}
        aria-valuenow={Math.round(value * 100)}
        aria-valuemin={Math.round(min * 100)}
        aria-valuemax={Math.round(max * 100)}
        aria-valuetext={`${Math.round(value * 100)}% for the first pane`}
        tabIndex={0}
        title="Drag, or use the arrow keys; Home resets"
        onPointerDown={drag}
        onKeyDown={keys}
        onDoubleClick={() => onChange(null)}
      />
      <div className="lab-split-pane">{end}</div>
    </div>
  );
}
