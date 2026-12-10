import { exercisesHref } from "@/features/labs/model/exercises";
import type { LabId } from "@/features/labs/model/types";
import { ListChecks } from "lucide-react";
import { Link } from "react-router-dom";

/** The small link a lab's landing page carries to its own practical exercises. */
export function LabExercisesLink({ lab }: { lab: LabId }) {
  return (
    <Link className="text-link lab-exercises-link" to={exercisesHref(lab)}>
      <ListChecks size={15} aria-hidden="true" />
      Exercises for this lab
    </Link>
  );
}
