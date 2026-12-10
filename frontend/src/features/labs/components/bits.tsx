import { StatusBadge, type StatusTone } from "@/design-system";
import { MODES } from "@/features/labs/model/exercises";
import type { ExerciseMode } from "@/features/labs/model/types";

const MODE_TONE: Record<ExerciseMode, StatusTone> = {
  guided: "info",
  research: "neutral",
  challenge: "warning",
};

/** The operating mode, in PRD §16's words; the colour only repeats them. */
export function ModeBadge({ mode }: { mode: ExerciseMode }) {
  return <StatusBadge tone={MODE_TONE[mode]}>{MODES[mode]}</StatusBadge>;
}

/** Every exercise works on labelled synthetic data (PRD §12.3). */
export function SyntheticNote({ text }: { text?: string }) {
  return (
    <div className="dl-notice" role="note">
      <StatusBadge tone="warning" symbol="◇">
        Synthetic data
      </StatusBadge>
      <span>
        {text ||
          "Every dataset is a labelled synthetic fixture or synthetic data you generate; simulated and hypothetical results are never actual performance."}
      </span>
    </div>
  );
}
