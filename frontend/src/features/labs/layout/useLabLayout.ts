import { useCallback, useMemo, useState } from "react";

import {
  clampSplit,
  emptyLayout,
  isDefault,
  readLayout,
  writeLayout,
  type PageLayout,
} from "@/features/labs/layout/layoutStore";

export type LabLayout = {
  layout: PageLayout;
  /** Set a split's share for its first pane; `null` returns it to the page's default. */
  setSplit: (id: string, share: number | null) => void;
  toggle: (id: string) => void;
  setOrder: (group: string, ids: string[]) => void;
  /** Whether anything differs from the page's default layout. */
  customised: boolean;
  reset: () => void;
};

/** A lab page's saved layout: splits, collapsed panels and panel order. */
export function useLabLayout(page: string): LabLayout {
  const [layout, setLayout] = useState(() => readLayout(page));
  const update = useCallback(
    (change: (current: PageLayout) => PageLayout) =>
      setLayout((current) => {
        const next = change(current);
        writeLayout(page, next);
        return next;
      }),
    [page],
  );
  return useMemo(
    () => ({
      layout,
      setSplit: (id, share) =>
        update((current) => {
          const splits = { ...current.splits };
          if (share === null) delete splits[id];
          else splits[id] = clampSplit(share);
          return { ...current, splits };
        }),
      toggle: (id) =>
        update((current) => {
          const collapsed = { ...current.collapsed };
          if (collapsed[id]) delete collapsed[id];
          else collapsed[id] = true;
          return { ...current, collapsed };
        }),
      setOrder: (group, ids) =>
        update((current) => ({
          ...current,
          order: { ...current.order, [group]: ids },
        })),
      customised: !isDefault(layout),
      reset: () => update(() => emptyLayout()),
    }),
    [layout, update],
  );
}
