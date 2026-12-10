import {
  STAGE,
  type ModelStage,
} from "@/features/research/model/modelRegistry";
import "@/features/research/research-registry.css";
import {
  Archive,
  BadgeCheck,
  CircleDashed,
  FlaskConical,
  Rocket,
  Tag,
  type LucideIcon,
} from "lucide-react";

const ICON: Record<ModelStage, LucideIcon> = {
  development: CircleDashed,
  validation: FlaskConical,
  approved: BadgeCheck,
  staging: Tag,
  production_ready: Rocket,
  archived: Archive,
};

/** A lifecycle stage: icon and words, never colour alone. */
export function StageBadge({ stage }: { stage: ModelStage }) {
  const meta = STAGE[stage];
  const Icon = ICON[stage];
  return (
    <span className={`registry-badge tone-${meta.tone}`} title={meta.hint}>
      <Icon size={13} aria-hidden="true" />
      <span className="sr-only">Stage: </span>
      {meta.label}
    </span>
  );
}

/** Says that a version was trained on generated data, as every badge must. */
export function SyntheticBadge() {
  return (
    <span
      className="registry-badge tone-info"
      title="Trained on generated data, not market history"
    >
      Synthetic data
    </span>
  );
}
