// The Dataset Version Manager's restore (PRD §8.2H): which versions can be
// restored, what the confirmation says, and how a restored version is labelled.
// A restore registers the earlier content as a new version; nothing is rewritten.
import type { DatasetDetail, VersionDetail } from "@/features/data/model/types";

export const REASON_MAX = 500;

export type Restorable = { ok: true } | { ok: false; reason: string };

/** The digest of a version's content (a restored version's is its source's). */
export function contentOf(version: VersionDetail): string {
  return version.content_sha256 ?? version.sha256;
}

/** Whether version `number` can be restored, and why not. Mirrors the API's 409s. */
export function restorable(
  versions: VersionDetail[],
  number: number,
): Restorable {
  const index = versions.findIndex((v) => v.number === number);
  if (index < 0) return { ok: false, reason: `Version ${number} is gone.` };
  const latest = versions[versions.length - 1];
  if (latest.number === number)
    return { ok: false, reason: "The latest version: nothing to restore." };
  if (contentOf(latest) === contentOf(versions[index]))
    return {
      ok: false,
      reason: `The latest version (v${latest.number}) already holds this content.`,
    };
  const added = versions
    .slice(index + 1)
    .find((v) => v.lineage.steps.some((s) => s.step === "store_reference"));
  if (added)
    return {
      ok: false,
      reason: `v${added.number} added actions or statements that a restore cannot leave out.`,
    };
  return { ok: true };
}

/** The number the restored version will get: numbers are never reused. */
export function nextNumber(detail: DatasetDetail): number {
  const issued = Number(
    (detail.lineage as { last_version?: unknown }).last_version ?? 0,
  );
  return (
    Math.max(
      Number.isFinite(issued) ? issued : 0,
      ...detail.versions.map((v) => v.number),
      0,
    ) + 1
  );
}

/** What the in-app confirmation says before a restore. */
export function restoreSummary(
  detail: DatasetDetail,
  version: VersionDetail,
): string {
  const latest = detail.versions[detail.versions.length - 1];
  return (
    `v${nextNumber(detail)} will be registered with the content of v${version.number} ` +
    `(content ${contentOf(version).slice(0, 12)}) and become the latest. ` +
    `v${version.number} to v${latest.number} stay as they are, and the restore is recorded ` +
    "with who made it, when and why."
  );
}

/** "Restored from v2", or null for a version that is not a restore. */
export function restoredFromLabel(version: VersionDetail): string | null {
  return version.restored_from
    ? `Restored from v${version.restored_from.number}`
    : null;
}

/** The request body: a trimmed reason, or none. */
export function restoreBody(reason: string): { reason: string } | undefined {
  const trimmed = reason.trim();
  return trimmed ? { reason: trimmed.slice(0, REASON_MAX) } : undefined;
}
