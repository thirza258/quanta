import type { ExperimentSummary } from "@/features/research/model/registry";
import {
  compareHref,
  MAX_COMPARE,
} from "@/features/research/model/optimization";
import { Scale } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

/** Pick 2 to 8 experiments with a completed run and open the comparison (labs M7). */
export function ComparePicker({
  experiments,
}: {
  experiments: ExperimentSummary[];
}) {
  const comparable = experiments.filter((e) => e.metrics !== null);
  const [chosen, setChosen] = useState<string[]>([]);
  if (comparable.length < 2) return null;
  const picked = chosen.filter((id) => comparable.some((e) => e.id === id));
  const toggle = (id: string) =>
    setChosen((ids) =>
      ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id],
    );
  const ready = picked.length >= 2 && picked.length <= MAX_COMPARE;
  return (
    <details className="registry-compare">
      <summary>
        <Scale size={15} aria-hidden="true" /> Compare experiments
      </summary>
      <fieldset>
        <legend className="sr-only">Experiments to compare</legend>
        {comparable.map((experiment) => (
          <label key={experiment.id}>
            <input
              type="checkbox"
              checked={picked.includes(experiment.id)}
              onChange={() => toggle(experiment.id)}
            />
            #{experiment.number} {experiment.title}
          </label>
        ))}
      </fieldset>
      {ready ? (
        <Link
          className="button primary small"
          to={compareHref({ experiments: picked })}
        >
          Compare {picked.length}
        </Link>
      ) : (
        <p className="muted" role="status">
          {picked.length > MAX_COMPARE
            ? `Choose at most ${MAX_COMPARE}.`
            : "Choose at least two experiments with a completed run."}
        </p>
      )}
    </details>
  );
}
