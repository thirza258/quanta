import { Button, StatusBadge } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { DataBadge } from "@/features/data/components/DataBadge";
import {
  DatasetPicker,
  NoDataset,
  useChosenDataset,
} from "@/features/data/components/DatasetPicker";
import { DiffTable } from "@/features/data/components/DiffTable";
import { RestoreDialog } from "@/features/data/components/RestoreDialog";
import { useDataLab } from "@/features/data/context";
import { useLoad } from "@/features/data/hooks/useLoad";
import {
  diffSummary,
  fieldSummary,
  isIdentical,
  pager,
  sourceVerdict,
} from "@/features/data/model/diff";
import {
  formatBytes,
  formatInstant,
  qualitySymbol,
  qualityTone,
  shortHash,
} from "@/features/data/model/labels";
import { restorable, restoredFromLabel } from "@/features/data/model/restore";
import type {
  ChangeKind,
  QualityStatus,
  VersionDetail,
} from "@/features/data/model/types";
import { Loading } from "@/shared/components/ui";
import { useState } from "react";

const PAGE = 100;

/** A dataset's versions, deletion of unreferenced ones, audited restore of earlier
 * ones (with an in-app confirmation), and the diff of any two. */
export default function Versions() {
  const { catalog, reloadCatalog } = useDataLab();
  const dataset = useChosenDataset(["security_store"]);
  const id = dataset?.id ?? "";
  const [refresh, setRefresh] = useState(0);
  const detail = useLoad(
    id ? () => dataApi.get(id) : null,
    `detail:${id}:${refresh}`,
  );
  const versions = detail.data?.versions ?? [];
  const latest = versions[versions.length - 1]?.number ?? 0;
  const previous = versions[versions.length - 2]?.number ?? latest;
  const [base, setBase] = useState<number | "">("");
  const [target, setTarget] = useState<number | "">("");
  const [change, setChange] = useState<ChangeKind | "">("");
  const [security, setSecurity] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");
  const [restoring, setRestoring] = useState<VersionDetail | null>(null);
  const [notice, setNotice] = useState("");
  const b =
    base === "" || !versions.some((v) => v.number === base) ? previous : base;
  const t =
    target === "" || !versions.some((v) => v.number === target)
      ? latest
      : target;
  const diff = useLoad(
    id && b && t
      ? () =>
          dataApi.diff(id, b, t, {
            offset,
            limit: PAGE,
            change: change || null,
            securityId: security.trim() || undefined,
          })
      : null,
    `diff:${id}:${b}:${t}:${offset}:${change}:${security.trim()}:${refresh}`,
  );

  async function remove(v: VersionDetail) {
    if (
      !window.confirm(
        `Delete version ${v.number}? Its blob is removed unless another version shares it.`,
      )
    )
      return;
    setError("");
    try {
      await dataApi.deleteVersion(id, v.number);
      setRefresh((n) => n + 1);
      reloadCatalog();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (catalog && !dataset) return <NoDataset />;
  const restores = detail.data?.restores ?? [];
  const d = diff.data;
  const page = d ? pager(d) : null;
  const reset = () => setOffset(0);
  return (
    <>
      <div className="dl-toolbar">
        <DatasetPicker kinds={["security_store"]} />
      </div>
      {error ? (
        <div className="dl-error" role="alert">
          {error}
        </div>
      ) : null}
      {notice ? (
        <p className="dl-muted" role="status">
          {notice}
        </p>
      ) : null}
      {detail.error ? <div className="dl-error">{detail.error}</div> : null}
      {!detail.data ? (
        <Loading label="Loading versions…" />
      ) : (
        <section className="dl-panel" aria-label="Versions">
          <h2>Versions ({versions.length})</h2>
          <div className="dl-scroll" style={{ maxHeight: 260 }}>
            <table className="dl-diff">
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  <th scope="col">Created</th>
                  <th scope="col">Source</th>
                  <th scope="col">Bars</th>
                  <th scope="col">Size</th>
                  <th scope="col">Checksum</th>
                  <th scope="col">Quality</th>
                  <th scope="col" />
                </tr>
              </thead>
              <tbody>
                {[...versions].reverse().map((v) => {
                  const bars =
                    typeof v.meta.bars === "object" ? v.meta.bars : null;
                  const step = v.lineage.steps.find(
                    (s) => s.step === "quality",
                  );
                  const quality = step
                    ? { status: step.status as QualityStatus }
                    : null;
                  const can = restorable(versions, v.number);
                  const from = restoredFromLabel(v);
                  return (
                    <tr key={v.number}>
                      <td>
                        v{v.number}
                        {from ? (
                          <span className="dl-restored">{from}</span>
                        ) : null}
                      </td>
                      <td>{formatInstant(v.created_at)}</td>
                      <td className="dl-mono" title={v.lineage.source}>
                        {v.lineage.source_ids.join(", ")}
                      </td>
                      <td className="num">
                        {bars ? bars.rows.toLocaleString("en-US") : "—"}
                      </td>
                      <td className="num">{formatBytes(bars?.size)}</td>
                      <td className="dl-hash">{shortHash(v.sha256)}</td>
                      <td>
                        {quality ? (
                          <StatusBadge
                            tone={qualityTone(quality.status)}
                            symbol={qualitySymbol(quality.status)}
                          >
                            {quality.status}
                          </StatusBadge>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td>
                        <span className="dl-actions">
                          <button
                            type="button"
                            className="dl-link"
                            disabled={!can.ok}
                            title={can.ok ? undefined : can.reason}
                            aria-label={`Restore version ${v.number}`}
                            onClick={() => {
                              setNotice("");
                              setRestoring(v);
                            }}
                          >
                            Restore
                          </button>
                          <button
                            type="button"
                            className="dl-link danger"
                            disabled={versions.length < 2}
                            title={
                              versions.length < 2
                                ? "The only version: delete the dataset instead."
                                : undefined
                            }
                            onClick={() => void remove(v)}
                          >
                            Delete
                          </button>
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {restores.length ? (
            <>
              <h3 className="dl-plain">Restores ({restores.length})</h3>
              <ul className="dl-muted" aria-label="Restore audit trail">
                {restores.map((r) => (
                  <li key={r.id}>
                    v{r.number} restored from v{r.from_number} ·{" "}
                    {formatInstant(r.created_at)} · by {r.actor} · content{" "}
                    <span className="dl-hash">
                      {shortHash(r.content_sha256)}
                    </span>
                    {r.reason ? ` · “${r.reason}”` : ""}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </section>
      )}
      {detail.data ? (
        <RestoreDialog
          detail={detail.data}
          version={restoring}
          onClose={() => setRestoring(null)}
          onRestored={(result) => {
            setRestoring(null);
            setNotice(
              `v${result.number} registered with the content of v${result.restored_from.number}.`,
            );
            setRefresh((n) => n + 1);
            reloadCatalog();
          }}
        />
      ) : null}
      {versions.length ? (
        <>
          <div className="dl-toolbar">
            <label>
              Base
              <select
                value={b}
                onChange={(e) => {
                  setBase(Number(e.target.value));
                  reset();
                }}
              >
                {versions.map((v) => (
                  <option key={v.number} value={v.number}>
                    v{v.number}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Target
              <select
                value={t}
                onChange={(e) => {
                  setTarget(Number(e.target.value));
                  reset();
                }}
              >
                {versions.map((v) => (
                  <option key={v.number} value={v.number}>
                    v{v.number}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Change
              <select
                value={change}
                onChange={(e) => {
                  setChange(e.target.value as ChangeKind | "");
                  reset();
                }}
              >
                <option value="">All</option>
                <option value="added">Added</option>
                <option value="removed">Removed</option>
                <option value="changed">Changed</option>
              </select>
            </label>
            <label>
              Security id
              <input
                value={security}
                onChange={(e) => {
                  setSecurity(e.target.value);
                  reset();
                }}
              />
            </label>
          </div>
          {diff.error ? (
            <div className="dl-error" role="alert">
              {diff.error}
            </div>
          ) : null}
          {d ? (
            <section className="dl-panel" aria-label="Diff">
              <div className="dl-actions" style={{ alignItems: "center" }}>
                <h2 className="dl-plain" style={{ margin: 0, flex: 1 }}>
                  v{d.base.number} → v{d.target.number}
                </h2>
                <DataBadge item={d} />
                <StatusBadge
                  tone={isIdentical(d) ? "positive" : "warning"}
                  symbol={isIdentical(d) ? "=" : "≠"}
                >
                  {isIdentical(d) ? "Identical records" : "Records differ"}
                </StatusBadge>
                <StatusBadge tone={d.source.modified ? "warning" : "neutral"}>
                  {d.source.modified ? "Source modified" : "Same source"}
                </StatusBadge>
              </div>
              <p className="dl-muted">
                {diffSummary(d)} · fields: {fieldSummary(d)}
              </p>
              <p className="dl-muted">{sourceVerdict(d)}</p>
              <dl className="dl-kv" style={{ marginBottom: "var(--space-3)" }}>
                <dt>Base source</dt>
                <dd className="dl-hash">
                  {d.base.source_ids.join(", ") || "—"} ·{" "}
                  {shortHash(d.source.base_sha256, 16)}
                </dd>
                <dt>Target source</dt>
                <dd className="dl-hash">
                  {d.target.source_ids.join(", ") || "—"} ·{" "}
                  {shortHash(d.source.target_sha256, 16)}
                </dd>
                <dt>Securities</dt>
                <dd>
                  added {d.securities.added.join(", ") || "none"} · removed{" "}
                  {d.securities.removed.join(", ") || "none"} · changed{" "}
                  {d.securities.changed.length}
                </dd>
              </dl>
              <DiffTable diff={d} />
              {page && page.total > 0 ? (
                <div className="dl-pager">
                  <span>
                    {page.from}–{page.to} of{" "}
                    {page.total.toLocaleString("en-US")}
                  </span>
                  <span className="dl-actions">
                    <Button
                      size="sm"
                      disabled={page.previous === null}
                      onClick={() => setOffset(page.previous ?? 0)}
                    >
                      Previous
                    </Button>
                    <Button
                      size="sm"
                      disabled={page.next === null}
                      onClick={() => setOffset(page.next ?? 0)}
                    >
                      Next
                    </Button>
                  </span>
                </div>
              ) : null}
            </section>
          ) : diff.loading ? (
            <Loading label="Comparing versions…" />
          ) : null}
        </>
      ) : null}
    </>
  );
}
