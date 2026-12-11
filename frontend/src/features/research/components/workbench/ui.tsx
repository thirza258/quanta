/** Pieces the Research Workbench hub's panels share (labs M15B). */
import { StatusBadge } from "@/features/research/components/experiment/ui";
import { RUN_STATUS } from "@/features/research/model/experiment";
import type { RunStatus } from "@/features/research/model/registry";
import {
  datasetLabel,
  pageInfo,
  type HubDataset,
} from "@/features/research/model/workbench";
import { EmptyState } from "@/shared/components/ui";
import { ChevronLeft, ChevronRight, CloudOff, RotateCcw } from "lucide-react";
import { useCallback, useEffect, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";

/** The panel's title (h2 under the page's h1) and what it is for. */
export function PanelHeading({
  id,
  title,
  children,
  action,
}: {
  id: string;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="wb-panel-head">
      <div>
        <h2 id={`${id}-title`}>{title}</h2>
        <p>{children}</p>
      </div>
      {action ? <div className="wb-panel-action">{action}</div> : null}
    </div>
  );
}

/** Whether a figure was computed on generated (simulated) or historical data. */
export function DataBadge({ dataset }: { dataset: HubDataset }) {
  const label = datasetLabel(dataset);
  return (
    <span
      className={`registry-badge ${dataset.synthetic ? "tone-info" : "tone-neutral"}`}
      title={dataset.label ?? undefined}
    >
      {label}
    </span>
  );
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const meta = RUN_STATUS[status] ?? {
    label: String(status),
    tone: "neutral" as const,
  };
  return <StatusBadge tone={meta.tone} label={meta.label} />;
}

export function LoadFailure({
  what,
  message,
  retry,
}: {
  what: string;
  message: string;
  retry: () => void;
}) {
  return (
    <div role="alert">
      <EmptyState
        icon={<CloudOff size={28} />}
        title={`${what} could not be loaded.`}
        description={message}
      >
        <button type="button" className="button secondary" onClick={retry}>
          <RotateCcw size={15} aria-hidden="true" />
          Try again
        </button>
      </EmptyState>
    </div>
  );
}

/** The page offset, kept in the address bar (`?offset=`) so a page can be linked. */
export function usePageOffset(): [number, (offset: number) => void] {
  const [params, setParams] = useSearchParams();
  const raw = Number(params.get("offset") ?? 0);
  const offset = Number.isInteger(raw) && raw > 0 ? raw : 0;
  const setOffset = useCallback(
    (next: number) =>
      setParams(
        (current) => {
          const query = new URLSearchParams(current);
          if (next > 0) query.set("offset", String(next));
          else query.delete("offset");
          return query;
        },
        { replace: false },
      ),
    [setParams],
  );
  return [offset, setOffset];
}

/** Reload every few seconds while something on the page is still running. */
export function useRefreshWhile(active: boolean, reload: () => void) {
  useEffect(() => {
    if (!active) return;
    const timer = setTimeout(reload, 3000);
    return () => clearTimeout(timer);
  }, [active, reload]);
}

export function Pager({
  total,
  offset,
  limit,
  noun,
  onOffset,
}: {
  total: number;
  offset: number;
  limit: number;
  noun: string;
  onOffset: (offset: number) => void;
}) {
  const info = pageInfo({ total, offset, limit });
  if (total <= limit && offset === 0) return null;
  return (
    <nav className="wb-pager" aria-label={`Pages of ${noun}`}>
      <button
        type="button"
        className="button secondary small"
        disabled={info.previous === null}
        onClick={() => info.previous !== null && onOffset(info.previous)}
      >
        <ChevronLeft size={15} aria-hidden="true" />
        Previous
      </button>
      <span className="muted" role="status">
        {info.label} {noun}
      </span>
      <button
        type="button"
        className="button secondary small"
        disabled={info.next === null}
        onClick={() => info.next !== null && onOffset(info.next)}
      >
        Next
        <ChevronRight size={15} aria-hidden="true" />
      </button>
    </nav>
  );
}
