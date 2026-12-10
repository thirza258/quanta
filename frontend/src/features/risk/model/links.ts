// How a report's links and settings read on screen and in the printable
// export: the research run it belongs to, the artifact it is registered as,
// the Monte Carlo correlation it used and where a simulated liquidity book
// came from (docs/RISK_LAB.md, "Reports").
import { instant, num, shortId } from "./format";
import type {
  ArtifactRef,
  LinkableRun,
  LiquiditySection,
  MonteCarlo,
  RunLink,
  SimulationOption,
} from "./types";

const BOOTSTRAPS = ["bootstrap", "block_bootstrap"];

/** The correlation a Monte Carlo section simulated with. */
export function correlationText(
  mc: Pick<MonteCarlo, "model" | "correlation">,
): string {
  if (typeof mc.correlation === "number")
    return `Override: every pair at ρ = ${num(mc.correlation, 2)}`;
  return BOOTSTRAPS.includes(mc.model ?? "")
    ? "Sample correlation (resampled rows)"
    : "Sample correlation";
}

export function runText(run: RunLink | null | undefined): string {
  if (!run) return "Not linked to a research run";
  return run.experiment_title
    ? `Run ${run.number} of “${run.experiment_title}”`
    : `Run ${run.number} of experiment ${shortId(run.experiment_id)}`;
}

export function runOptionLabel(run: LinkableRun): string {
  const kind = run.kind && run.kind !== "run" ? ` (${run.kind})` : "";
  return `${run.experiment_title} · run ${run.number}${kind} · ${instant(run.finished_at ?? run.created_at)}`;
}

export function simulationOptionLabel(simulation: SimulationOption): string {
  return `${shortId(simulation.id)} · seed ${simulation.seed} · ${simulation.headline.trades} trades · ${instant(simulation.created_at)}`;
}

export function artifactText(artifact: ArtifactRef | null | undefined): string {
  if (!artifact) return "Not registered (stored before reports were artifacts)";
  return `${shortId(artifact.id)} · sha256 ${artifact.sha256.slice(0, 12)}`;
}

/** Where a liquidity section's simulated book came from; null when it has none. */
export function bookSourceText(
  section: LiquiditySection | null | undefined,
): string | null {
  const used = section?.inputs?.simulation;
  if (!used) return null;
  const at = num(used.snapshot.time_ms / 1000, 1);
  return (
    `Depth and spreads of ${used.positions.join(", ")} from simulation ` +
    `${shortId(used.simulation_id)} (seed ${used.seed}), snapshot ${used.snapshot.index} ` +
    `at ${at} s (${used.snapshot.selected}); mean spread ${num(used.spread * 1e4, 1)} bp ` +
    `over ${used.spread_snapshots} snapshots. Simulated, not market data; ADV and ` +
    "volatility are not from the simulation."
  );
}
