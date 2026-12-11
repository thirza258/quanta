import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * A table filter kept in the URL's query, so a filtered list can be linked,
 * pinned and found again with Back. Typing replaces the history entry rather
 * than adding one per letter.
 */
export function useUrlFilter(param: string): {
  filter: string;
  onFilterChange: (text: string) => void;
} {
  const [params, setParams] = useSearchParams();
  const filter = params.get(param) ?? "";
  const onFilterChange = useCallback(
    (text: string) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (text) next.set(param, text);
          else next.delete(param);
          return next;
        },
        { replace: true },
      ),
    [param, setParams],
  );
  return { filter, onFilterChange };
}
