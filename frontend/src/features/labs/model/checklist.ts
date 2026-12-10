/**
 * The learner's ticks against an exercise's evaluation criteria.
 *
 * They are learner state like a completed lesson or an exam draft, so they live
 * in the workspace (`exerciseChecks`, by exercise id): saved on this device for
 * a guest and synced with the account once signed in, through the workspace's
 * existing save. Nothing here talks to the server.
 */
import type { Criterion } from "@/features/labs/model/types";
import type { WorkspaceState } from "@/features/workspace/model/types";

export function checkedCriteria(
  state: WorkspaceState,
  exerciseId: string,
): string[] {
  return state.exerciseChecks[exerciseId] ?? [];
}

function withChecks(
  state: WorkspaceState,
  exerciseId: string,
  ids: string[],
): WorkspaceState {
  const others = Object.fromEntries(
    Object.entries(state.exerciseChecks).filter(([id]) => id !== exerciseId),
  );
  return {
    ...state,
    exerciseChecks: ids.length ? { ...others, [exerciseId]: ids } : others,
  };
}

/** Tick the criterion if it is not ticked, untick it if it is. */
export function toggleCriterion(
  state: WorkspaceState,
  exerciseId: string,
  criterionId: string,
): WorkspaceState {
  const checked = checkedCriteria(state, exerciseId);
  return withChecks(
    state,
    exerciseId,
    checked.includes(criterionId)
      ? checked.filter((id) => id !== criterionId)
      : [...checked, criterionId],
  );
}

/** Untick every criterion of one exercise; the same state when none is ticked. */
export function clearCriteria(
  state: WorkspaceState,
  exerciseId: string,
): WorkspaceState {
  if (!(exerciseId in state.exerciseChecks)) return state;
  return withChecks(state, exerciseId, []);
}

/** How many of the exercise's criteria are ticked; a stale tick counts for nothing. */
export function checklistProgress(
  criteria: Criterion[],
  checked: string[],
): { done: number; total: number } {
  const ticked = new Set(checked);
  return {
    done: criteria.filter((criterion) => ticked.has(criterion.id)).length,
    total: criteria.length,
  };
}
