import type {
  ExperimentEdit,
  ExperimentEditField,
} from "@/features/research/model/registry";

/**
 * Audited edits (labs item 13, PRD §14): after an experiment's first result,
 * each change to its title, specification or notebook is kept with the values
 * before and after. These helpers turn one edit into lines a person can read.
 */

export const EDIT_FIELD_LABEL: Record<ExperimentEditField, string> = {
  title: "Title",
  spec_sha256: "Specification",
  strategy_version_id: "Strategy version",
  conclusion: "Conclusion",
  limitations: "Limitations",
  decision: "Decision",
};

/** Fields whose values are digests or ids, shown shortened. */
const IDENTIFIERS = new Set<ExperimentEditField>([
  "spec_sha256",
  "strategy_version_id",
]);

const PREVIEW = 160;

export type EditChange = {
  field: ExperimentEditField;
  label: string;
  before: string;
  after: string;
};

function shown(field: ExperimentEditField, value: string | null | undefined) {
  if (value == null || value === "") return "(empty)";
  if (IDENTIFIERS.has(field)) return value.slice(0, 12);
  return value.length > PREVIEW ? `${value.slice(0, PREVIEW - 1)}…` : value;
}

/** One line per changed field, in the order the server recorded them. */
export function editChanges(edit: ExperimentEdit): EditChange[] {
  return edit.fields.map((field) => ({
    field,
    label: EDIT_FIELD_LABEL[field] ?? field,
    before: shown(field, edit.before[field]),
    after: shown(field, edit.after[field]),
  }));
}

/** "Title and Conclusion", "Title, Decision and Limitations". */
export function editSummary(edit: ExperimentEdit): string {
  const labels = edit.fields.map((field) => EDIT_FIELD_LABEL[field] ?? field);
  if (labels.length <= 1) return labels[0] ?? "Nothing";
  return `${labels.slice(0, -1).join(", ")} and ${labels[labels.length - 1]}`;
}
