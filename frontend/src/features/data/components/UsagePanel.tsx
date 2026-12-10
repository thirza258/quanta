import { dataApi } from "@/features/data/api/client";
import { useLoad } from "@/features/data/hooks/useLoad";
import { formatBytes, usedShare } from "@/features/data/model/labels";

/** Retained bytes against the owner's cap, and the ingestion limits. */
export function UsagePanel({ refresh }: { refresh: string }) {
  const usage = useLoad(() => dataApi.usage(), `usage:${refresh}`);
  const u = usage.data;
  if (usage.error) return <div className="dl-error">{usage.error}</div>;
  if (!u) return null;
  const share = usedShare(u.bytes.used, u.bytes.cap);
  const level = share >= 1 ? "full" : share >= 0.8 ? "high" : "";
  return (
    <section className="dl-panel" aria-label="Storage and limits">
      <h2>Storage {u.guest ? "· guest" : ""}</h2>
      <div className="dl-muted">
        {formatBytes(u.bytes.used)} of {formatBytes(u.bytes.cap)} used (
        {(share * 100).toFixed(1)}
        %) · {formatBytes(u.bytes.staging)} staged by ingestion jobs
      </div>
      <div
        className={`dl-meter ${level}`}
        role="meter"
        aria-label="Storage used"
        aria-valuemin={0}
        aria-valuemax={u.bytes.cap}
        aria-valuenow={u.bytes.used}
      >
        <span style={{ width: `${share * 100}%` }} />
      </div>
      <dl className="dl-kv" style={{ marginTop: "var(--space-3)" }}>
        <dt>Stores / snapshots</dt>
        <dd>
          {u.counts.stores} of {u.counts.max_stores} · {u.counts.snapshots} of{" "}
          {u.counts.max_snapshots}
        </dd>
        <dt>Upload cap</dt>
        <dd>
          {formatBytes(u.limits.upload_bytes)} ·{" "}
          {u.limits.rows.toLocaleString("en-US")} rows · {u.limits.seconds}s per
          request
        </dd>
        <dt>Ingestion</dt>
        <dd>
          Synchronous, resumable · {u.formats.join(", ").toUpperCase()}
          {u.limits.rest ? " · REST (allowlisted hosts)" : ""}
        </dd>
      </dl>
      {u.guest ? (
        <p className="dl-muted" style={{ marginTop: "var(--space-2)" }}>
          Guests have a small quota and short ingestion budgets. Sign in for
          more room.
        </p>
      ) : null}
    </section>
  );
}
