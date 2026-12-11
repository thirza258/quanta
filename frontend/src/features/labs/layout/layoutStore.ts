// Lab page layouts (PRD §11.3: resizable panels, configurable dashboards, persistent
// layouts). One entry per page in this browser's localStorage, versioned, and read
// defensively: a stored value that is not what this version writes is dropped, so a
// corrupt entry never breaks a page.

export const LAYOUT_VERSION = 1;
const PREFIX = "quanta.labLayout.";

/** A split's share for its first pane stays inside these bounds whatever is stored. */
export const SPLIT_MIN = 0.2;
export const SPLIT_MAX = 0.8;

export type PageLayout = {
  v: typeof LAYOUT_VERSION;
  /** Each split's share for its first pane, by split id. */
  splits: Record<string, number>;
  /** Collapsed panels, by panel id. */
  collapsed: Record<string, boolean>;
  /** Each panel group's order, by group id. */
  order: Record<string, string[]>;
};

export function emptyLayout(): PageLayout {
  return { v: LAYOUT_VERSION, splits: {}, collapsed: {}, order: {} };
}

export function clampSplit(
  value: number,
  min = SPLIT_MIN,
  max = SPLIT_MAX,
): number {
  return Math.min(max, Math.max(min, value));
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

/** What was stored, keeping only the values this version understands. */
export function parseLayout(raw: string | null): PageLayout {
  const layout = emptyLayout();
  if (!raw) return layout;
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return layout;
  }
  if (!isRecord(value) || value.v !== LAYOUT_VERSION) return layout;
  if (isRecord(value.splits))
    for (const [id, share] of Object.entries(value.splits))
      if (typeof share === "number" && Number.isFinite(share))
        layout.splits[id] = clampSplit(share);
  if (isRecord(value.collapsed))
    for (const [id, closed] of Object.entries(value.collapsed))
      if (closed === true) layout.collapsed[id] = true;
  if (isRecord(value.order))
    for (const [group, ids] of Object.entries(value.order))
      if (Array.isArray(ids) && ids.every((id) => typeof id === "string"))
        layout.order[group] = [...new Set(ids as string[])];
  return layout;
}

export function readLayout(page: string): PageLayout {
  try {
    return parseLayout(localStorage.getItem(PREFIX + page));
  } catch {
    return emptyLayout();
  }
}

export function writeLayout(page: string, layout: PageLayout): void {
  try {
    if (isDefault(layout)) localStorage.removeItem(PREFIX + page);
    else localStorage.setItem(PREFIX + page, JSON.stringify(layout));
  } catch {
    // Private mode or a full store: the layout just is not kept.
  }
}

export function isDefault(layout: PageLayout): boolean {
  return (
    !Object.keys(layout.splits).length &&
    !Object.keys(layout.collapsed).length &&
    !Object.keys(layout.order).length
  );
}

/** The saved order of the panels a page shows now: known ids first, new ones after. */
export function orderedIds(
  saved: string[] | undefined,
  ids: string[],
): string[] {
  const present = new Set(ids);
  const kept = (saved ?? []).filter((id) => present.has(id));
  return [...kept, ...ids.filter((id) => !kept.includes(id))];
}

/** `order` with `id` moved by `delta` places, or unchanged at either end. */
export function moved(order: string[], id: string, delta: number): string[] {
  const from = order.indexOf(id);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= order.length) return order;
  const next = [...order];
  next.splice(from, 1);
  next.splice(to, 0, id);
  return next;
}
