import type { ActionKind, Tone } from "@/features/research/model/experiment";
import { REPRODUCTION } from "@/features/research/model/experiment";
import type {
  Reproduction,
  RunSummary,
} from "@/features/research/model/registry";

/**
 * The actions on a completed run (labs M14b): reproduce it on the dataset
 * version it read, re-run it on the current data, fork its experiment, and
 * cancel a run that is still queued or running.
 */

/** What each kind of copy repeats, as the buttons and verdicts name it. */
export const COPY_KIND = {
  reproduce: {
    button: "Reproduce",
    noun: "reproduction on the pinned dataset version",
  },
  rerun: { button: "Re-run on current data", noun: "re-run on current data" },
} as const;

export type CopyKind = keyof typeof COPY_KIND;

/** Reproduce, re-run and fork need a completed run and nothing in progress. */
export function copyActionState({
  hasRun,
  running,
  busy,
}: {
  hasRun: boolean;
  running: boolean;
  busy: ActionKind | null;
}): { disabled: boolean; title: string | undefined } {
  if (!hasRun) return { disabled: true, title: "Complete a run first" };
  if (running) return { disabled: true, title: "A run is in progress" };
  if (busy) return { disabled: true, title: "Another action is in progress" };
  return { disabled: false, title: undefined };
}

/**
 * The cancel button, unlike the others, is live while a run is in progress.
 * Once asked, or once the job is cancelling, it waits for the run to end.
 */
export function cancelState(
  run: Pick<RunSummary, "status" | "job"> | null,
  requested: boolean,
): { visible: boolean; disabled: boolean; label: string } {
  const active = !!run && (run.status === "queued" || run.status === "running");
  if (!active) return { visible: false, disabled: true, label: "Cancel run" };
  const cancelling = requested || run.job?.state === "cancelling";
  return {
    visible: true,
    disabled: cancelling,
    label: cancelling ? "Cancelling…" : "Cancel run",
  };
}

/** The verdict, worded for the kind of copy, and the inputs that changed. */
export function verdictSummary(
  reproduction: Reproduction,
  kind: CopyKind,
): { label: string; tone: Tone; text: string; changed: string[] } {
  const verdict = REPRODUCTION[reproduction.verdict];
  const noun = COPY_KIND[kind].noun;
  const subject = `The ${noun}`;
  const changed = reproduction.changed_inputs;
  let text: string;
  if (reproduction.verdict === "identical")
    text = `${subject} reproduced every output exactly.`;
  else if (reproduction.verdict === "equivalent")
    text = `${subject} matched within numerical tolerance.`;
  else
    text = `${subject} did not match the original run. ${
      changed.length
        ? `Changed inputs: ${changed.join(", ")}.`
        : "No recorded input changed."
    }`;
  if (reproduction.verdict !== "different" && changed.length)
    text += ` Changed inputs: ${changed.join(", ")}.`;
  return { label: verdict.label, tone: verdict.tone, text, changed };
}

/** The newest completed reproduction or re-run of a run, or null. */
export function latestCopy(
  runs: RunSummary[],
  runId: string | null | undefined,
): RunSummary | null {
  if (!runId) return null;
  return runs.reduce<RunSummary | null>(
    (latest, run) =>
      (run.kind === "rerun" || run.kind === "reproduce") &&
      run.rerun_of === runId &&
      run.status === "completed" &&
      (!latest || run.number > latest.number)
        ? run
        : latest,
    null,
  );
}

export const copyKindOf = (run: Pick<RunSummary, "kind"> | null): CopyKind =>
  run?.kind === "rerun" ? "rerun" : "reproduce";
