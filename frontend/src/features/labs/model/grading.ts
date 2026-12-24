/**
 * Challenge grading (PRD §16): turning what the learner typed into the links the
 * API grades, and describing each criterion's result. Kept apart from the page so
 * that it can be tested without a browser.
 */
import type { StatusTone } from "@/design-system";
import type {
  CriterionStatus,
  Evaluation,
  EvaluationLink,
  SubmissionSlot,
} from "@/features/labs/model/types";

export const SOURCE_LABELS: Record<SubmissionSlot["source"], string> = {
  simulation: "Market simulation",
  run: "Research run",
  risk_report: "Risk report",
};

/** A stable key for a slot's text box. */
export function slotKey(slot: SubmissionSlot): string {
  return `${slot.source}:${slot.role ?? ""}`;
}

/** The ids typed into one slot: separated by spaces, commas or new lines. */
export function parseIds(text: string): string[] {
  return [...new Set(text.split(/[\s,;]+/).filter(Boolean))];
}

export type Prepared = { links: EvaluationLink[]; short: string[] };

/**
 * The links of every slot, and the slots that have fewer ids than they ask for. A
 * short slot does not stop the request: the evaluation then says which checks
 * are missing their links.
 */
export function prepareLinks(
  slots: SubmissionSlot[],
  typed: Record<string, string>,
): Prepared {
  const links: EvaluationLink[] = [];
  const short: string[] = [];
  for (const slot of slots) {
    const ids = parseIds(typed[slotKey(slot)] ?? "");
    if (ids.length < slot.min) short.push(slot.text);
    for (const id of ids) {
      links.push(
        slot.role
          ? { source: slot.source, id, role: slot.role }
          : { source: slot.source, id },
      );
    }
  }
  return { links, short };
}

export const STATUS_TEXT: Record<CriterionStatus, string> = {
  pass: "Passed",
  fail: "Failed",
  missing: "Needs links",
  self: "Assess yourself",
};

export const STATUS_TONE: Record<CriterionStatus, StatusTone> = {
  pass: "positive",
  fail: "negative",
  missing: "warning",
  self: "neutral",
};

export const OVERALL: Record<
  Evaluation["status"],
  { text: string; tone: StatusTone }
> = {
  passed: { text: "Every graded criterion passed", tone: "positive" },
  failed: { text: "A graded criterion failed", tone: "negative" },
  incomplete: { text: "Some checks need more links", tone: "warning" },
};
