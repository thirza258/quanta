import { Modal } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import {
  REASON_MAX,
  restoreBody,
  restoreSummary,
} from "@/features/data/model/restore";
import type {
  DatasetDetail,
  RestoreResult,
  VersionDetail,
} from "@/features/data/model/types";
import { LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";

/** The confirmation's content: what will happen, an optional reason, and the actions. */
export function RestoreForm({
  number,
  summary,
  reason,
  onReason,
  busy,
  error,
  onCancel,
  onConfirm,
}: {
  number: number;
  summary: string;
  reason: string;
  onReason: (value: string) => void;
  busy: boolean;
  error: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <form
      className="dl-restore"
      onSubmit={(e) => {
        e.preventDefault();
        onConfirm();
      }}
    >
      <p className="dl-muted">{summary}</p>
      <label>
        Reason (optional, kept in the audit record)
        <textarea
          value={reason}
          maxLength={REASON_MAX}
          rows={3}
          disabled={busy}
          onChange={(e) => onReason(e.target.value)}
        />
      </label>
      {error ? (
        <p className="error-message" role="alert">
          {error}
        </p>
      ) : null}
      <div className="dialog-actions">
        <button
          type="button"
          className="button secondary"
          onClick={onCancel}
          disabled={busy}
        >
          Cancel
        </button>
        <button type="submit" className="button primary" disabled={busy}>
          {busy ? (
            <LoaderCircle size={15} className="spin" aria-hidden="true" />
          ) : null}
          Restore v{number}
        </button>
      </div>
    </form>
  );
}

/** The in-app confirmation of a restore; `version` null keeps it closed. */
export function RestoreDialog({
  detail,
  version,
  onClose,
  onRestored,
}: {
  detail: DatasetDetail;
  version: VersionDetail | null;
  onClose: () => void;
  onRestored: (result: RestoreResult) => void;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const number = version?.number;
  useEffect(() => {
    setReason("");
    setError("");
  }, [number]);

  async function submit() {
    if (!version) return;
    setBusy(true);
    setError("");
    try {
      const result = await dataApi.restoreVersion(
        detail.id,
        version.number,
        restoreBody(reason)?.reason,
      );
      onRestored(result);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={version !== null}
      onOpenChange={(open) => {
        if (!open && !busy) onClose();
      }}
      title={version ? `Restore version ${version.number}?` : "Restore"}
    >
      {version ? (
        <RestoreForm
          number={version.number}
          summary={restoreSummary(detail, version)}
          reason={reason}
          onReason={setReason}
          busy={busy}
          error={error}
          onCancel={onClose}
          onConfirm={() => void submit()}
        />
      ) : null}
    </Modal>
  );
}
