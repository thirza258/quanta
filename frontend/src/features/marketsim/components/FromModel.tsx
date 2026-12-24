import { marketApi } from "@/features/marketsim/api/client";
import type { AgentConfig, SimConfig } from "@/features/marketsim/model/types";
import {
  HELD_STAGES,
  modelApi,
  type ModelSummary,
} from "@/features/research/model/modelRegistry";
import { useEffect, useState } from "react";

/**
 * Adds a registered model to the simulation as a `signal` agent (labs PRD §6.2E:
 * Staging means "available for controlled simulation"). The server runs the model's
 * strategy on its training data and returns the agent with its schedule; the
 * simulation then needs neither the registry nor the sandbox to replay.
 */
export function FromModel({
  config,
  onAdd,
}: {
  config: SimConfig;
  onAdd: (agent: AgentConfig) => void;
}) {
  const [models, setModels] = useState<ModelSummary[] | null>(null);
  const [choice, setChoice] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    modelApi
      .list()
      .then((list) => live && setModels(list.models))
      .catch(() => live && setModels([]));
    return () => {
      live = false;
    };
  }, []);
  const ready = (models ?? []).flatMap((m) =>
    HELD_STAGES.filter((stage) => m.holders[stage] !== null).map((stage) => ({
      key: `${m.id}:${m.holders[stage]}`,
      model: m,
      version: m.holders[stage] as number,
      stage,
    })),
  );
  if (models === null || ready.length === 0)
    return (
      <p className="dl-muted">
        A model version in Staging can join a run as a signal agent. Promote one
        in the Model Registry to see it here.
      </p>
    );
  const add = async () => {
    const picked = ready.find((r) => r.key === choice) ?? ready[0];
    setBusy(true);
    setMessage(null);
    try {
      const detail = await modelApi.get(picked.model.id);
      const version = detail.versions.find((v) => v.version === picked.version);
      if (!version) throw new Error("That version is no longer registered.");
      const lot = Number(config.market.lot_size) || 1;
      const { pre_open_s, continuous_s } = config.session;
      const barMs = 30_000;
      const startMs = (pre_open_s + 30) * 1000;
      const bars = Math.max(
        2,
        Math.floor((continuous_s * 1000 - 60_000) / barMs),
      );
      const answer = await marketApi.signalAgent({
        model_version_id: version.id,
        quantity: Math.max(lot, Math.round(1000 / lot) * lot),
        bar_ms: barMs,
        start_ms: startMs,
        bars,
      });
      const taken = new Set(config.agents.map((a) => a.name));
      let name = answer.agent.name;
      for (let n = 2; taken.has(name); n += 1)
        name = `${answer.agent.name} ${n}`;
      onAdd({ ...answer.agent, name });
      setMessage(answer.evidence);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div
      className="dl-actions"
      style={{ alignItems: "center", flexWrap: "wrap" }}
    >
      <label
        className="dl-muted"
        style={{ display: "flex", gap: 6, alignItems: "center" }}
      >
        From a staging model
        <select
          value={choice || ready[0].key}
          onChange={(e) => setChoice(e.target.value)}
        >
          {ready.map((r) => (
            <option key={r.key} value={r.key}>
              {r.model.name} v{r.version} (
              {r.stage === "staging" ? "Staging" : "Production-ready"})
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        className="button secondary small"
        disabled={busy}
        onClick={add}
      >
        {busy ? "Running the model…" : "Add as signal agent"}
      </button>
      {message ? (
        <p className="dl-muted" role="status">
          {message}
        </p>
      ) : null}
    </div>
  );
}
