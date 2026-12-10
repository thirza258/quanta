import { StatusBadge } from "@/design-system";
import { DIFF_FIELDS, diffRows } from "@/features/data/model/diff";
import type { Diff } from "@/features/data/model/types";

/**
 * One row per added, removed or changed record. A changed cell shows the old
 * value struck through and the new one, and is shaded; the row's change kind is
 * spelled out, so nothing relies on colour alone.
 */
export function DiffTable({ diff }: { diff: Diff }) {
  const rows = diffRows(diff);
  if (!rows.length)
    return <p className="dl-muted">No record differs on this page.</p>;
  return (
    <div className="dl-scroll">
      <table className="dl-diff">
        <caption className="sr-only">
          Records that differ between version {diff.base.number} and version{" "}
          {diff.target.number}
        </caption>
        <thead>
          <tr>
            <th scope="col">Change</th>
            <th scope="col">Security</th>
            <th scope="col">Session</th>
            {DIFF_FIELDS.map((field) => (
              <th key={field} scope="col">
                {field}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className={row.change}>
              <td>
                <StatusBadge tone={row.tone} symbol={row.symbol}>
                  {row.label}
                </StatusBadge>
              </td>
              <td className="dl-mono">{row.securityId}</td>
              <td>{row.time}</td>
              {row.cells.map((cell) => (
                <td
                  key={cell.field}
                  className={`num${cell.changed ? " changed" : ""}`}
                  title={
                    cell.changed ? `${cell.before} → ${cell.after}` : undefined
                  }
                >
                  {row.change === "changed" ? (
                    cell.changed ? (
                      <>
                        <span className="was">{cell.before}</span>
                        {cell.after}
                      </>
                    ) : (
                      cell.after
                    )
                  ) : row.change === "added" ? (
                    cell.after
                  ) : (
                    cell.before
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
