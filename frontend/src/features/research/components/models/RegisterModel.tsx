import { Notice } from "@/features/research/components/experiment/ui";
import {
  modelApi,
  type ModelSummary,
  type VersionSource,
} from "@/features/research/model/modelRegistry";
import { ApiError } from "@/shared/api/client";
import { Boxes, LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

const NEW = "";

/**
 * Register a completed run, or one trial of a study, as a model version (labs
 * M8): as the first version of a new model or the next version of an existing
 * one. On success it opens the model.
 */
export function RegisterModel({
  runId,
  trials,
  bestTrial,
  configurations = false,
  defaultName,
  hint,
}: {
  runId: string;
  /**
   * A study's complete trials; the best is preselected. Without a best (a
   * multi-objective study's front), the user must choose one.
   */
  trials?: { number: number; label: string }[];
  bestTrial?: number | null;
  /** Offer the train/test selection or the base configuration of a run. */
  configurations?: boolean;
  defaultName: string;
  /** A note shown under the fields. */
  hint?: string;
}) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [models, setModels] = useState<ModelSummary[] | null>(null);
  const [target, setTarget] = useState(NEW);
  const [name, setName] = useState(defaultName);
  const [note, setNote] = useState("");
  const [configuration, setConfiguration] = useState<"selected" | "base">(
    "selected",
  );
  const [trial, setTrial] = useState<number | null>(bestTrial ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || models) return;
    let cancelled = false;
    modelApi
      .list()
      .then((list) => {
        if (!cancelled) setModels(list.models);
      })
      .catch(() => {
        if (!cancelled) setModels([]);
      });
    return () => {
      cancelled = true;
    };
  }, [open, models]);

  if (!open)
    return (
      <button
        type="button"
        className="button secondary small"
        onClick={() => setOpen(true)}
      >
        <Boxes size={13} aria-hidden="true" />
        Register as a model version
      </button>
    );

  const submit = async () => {
    const source: VersionSource = { run_id: runId, note };
    if (trials && trial != null) source.trial_number = trial;
    if (configurations) source.configuration = configuration;
    setBusy(true);
    setError("");
    try {
      const detail =
        target === NEW
          ? await modelApi.create({ name: name.trim(), version: source })
          : await modelApi.addVersion(target, source);
      navigate(`/models/${detail.id}`);
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : "The model could not be registered.",
      );
      setBusy(false);
    }
  };

  return (
    <form
      className="xd-card model-register"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <div className="xd-card-head">
        <h3>Register as a model version</h3>
        <p className="xd-hint">
          The version keeps this run, its dataset version and a validation
          report frozen now.
        </p>
      </div>
      <div className="xd-study-fields">
        <label>
          Model
          <select
            value={target}
            onChange={(event) => setTarget(event.target.value)}
          >
            <option value={NEW}>A new model</option>
            {(models ?? []).map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} (next: v{m.versions + 1})
              </option>
            ))}
          </select>
        </label>
        {target === NEW ? (
          <label>
            Name
            <input
              value={name}
              maxLength={80}
              required
              onChange={(event) => setName(event.target.value)}
            />
          </label>
        ) : null}
        {configurations ? (
          <label>
            Configuration
            <select
              value={configuration}
              onChange={(event) =>
                setConfiguration(event.target.value as "selected" | "base")
              }
            >
              <option value="selected">Selected on the training window</option>
              <option value="base">Base configuration</option>
            </select>
          </label>
        ) : null}
        {trials ? (
          <label>
            Trial
            <select
              value={trial ?? ""}
              required
              onChange={(event) => setTrial(Number(event.target.value))}
            >
              {trial == null ? (
                <option value="" disabled>
                  Choose a trial
                </option>
              ) : null}
              {trials.map((t) => (
                <option key={t.number} value={t.number}>
                  {t.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <label>
          Note (optional)
          <input
            value={note}
            maxLength={2000}
            onChange={(event) => setNote(event.target.value)}
          />
        </label>
      </div>
      {hint ? <p className="xd-hint">{hint}</p> : null}
      {trials && trial != null && bestTrial != null && trial !== bestTrial ? (
        <p className="xd-hint">
          Only the best trial was run on the test window. Another trial has no
          out-of-sample result, so it cannot be approved.
        </p>
      ) : null}
      {error ? (
        <Notice tone="fail" onDismiss={() => setError("")}>
          {error}
        </Notice>
      ) : null}
      <div className="xd-inline-actions">
        <button
          type="submit"
          className="button primary small"
          disabled={
            busy ||
            (target === NEW && !name.trim()) ||
            (trials != null && trial == null)
          }
        >
          {busy ? (
            <LoaderCircle size={14} className="spin" aria-hidden="true" />
          ) : (
            <Boxes size={13} aria-hidden="true" />
          )}
          Register
        </button>
        <button
          type="button"
          className="button secondary small"
          onClick={() => setOpen(false)}
          disabled={busy}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
