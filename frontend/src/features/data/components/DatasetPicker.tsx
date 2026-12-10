import { DataBadge } from "@/features/data/components/DataBadge";
import { useDataLab } from "@/features/data/context";
import { kindLabel } from "@/features/data/model/labels";
import type { DatasetKind, DatasetSummary } from "@/features/data/model/types";
import { EmptyState } from "@/shared/components/ui";
import { Database } from "lucide-react";
import { useEffect } from "react";
import { Link } from "react-router-dom";

/**
 * The dataset a page looks at. Picks the first matching dataset when none is
 * chosen, and says what to do when the catalogue has none.
 */
export function useChosenDataset(kinds?: DatasetKind[]): DatasetSummary | null {
  const { catalog, datasetId, selectDataset } = useDataLab();
  const choices = (catalog?.datasets ?? []).filter(
    (d) => !kinds || kinds.includes(d.kind),
  );
  const chosen = choices.find((d) => d.id === datasetId) ?? null;
  const fallback = choices[0]?.id ?? "";
  useEffect(() => {
    if (catalog && !chosen && fallback) selectDataset(fallback);
  }, [catalog, chosen, fallback, selectDataset]);
  return chosen;
}

export function DatasetPicker({ kinds }: { kinds?: DatasetKind[] }) {
  const { catalog, datasetId, selectDataset } = useDataLab();
  const choices = (catalog?.datasets ?? []).filter(
    (d) => !kinds || kinds.includes(d.kind),
  );
  const chosen = choices.find((d) => d.id === datasetId);
  return (
    <label className="dl-grow">
      Dataset
      <select
        value={chosen?.id ?? ""}
        onChange={(e) => selectDataset(e.target.value)}
      >
        {choices.length === 0 ? <option value="">No dataset</option> : null}
        {choices.map((d) => (
          <option key={d.id} value={d.id}>
            {d.name} — {kindLabel(d.kind)} · v{d.number ?? "?"}
            {d.synthetic ? " · synthetic" : " · user-supplied"}
          </option>
        ))}
      </select>
      {chosen ? <DataBadge item={chosen} /> : null}
    </label>
  );
}

export function NoDataset() {
  return (
    <EmptyState
      icon={<Database size={22} />}
      title="No dataset yet"
      description="Load the labelled synthetic fixture or upload a CSV or Parquet file to start."
    >
      <div className="dl-actions">
        <Link className="button primary small" to="/data-lab">
          Open the catalog
        </Link>
        <Link className="button secondary small" to="/data-lab/ingestion">
          Upload a file
        </Link>
      </div>
    </EmptyState>
  );
}
