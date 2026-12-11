// How a fitted Monte Carlo model reads on screen and in the printable export
// (docs/RISK_LAB.md, "Fitted models"). The server estimates every figure; this
// only picks the ones a one-line summary shows.
import { num } from "./format";
import type {
  CopulaParameters,
  FittedModel,
  GarchParameters,
  JumpParameters,
  RegimeParameters,
} from "./types";

export function garchOf(fit: FittedModel): GarchParameters | null {
  return fit.model === "garch" || fit.model === "dcc_garch"
    ? (fit.parameters as GarchParameters)
    : null;
}

export function regimesOf(fit: FittedModel): RegimeParameters | null {
  return fit.model === "regime_switching"
    ? (fit.parameters as RegimeParameters)
    : null;
}

export function jumpsOf(fit: FittedModel): JumpParameters | null {
  return fit.model === "jump_diffusion"
    ? (fit.parameters as JumpParameters)
    : null;
}

export function copulaOf(fit: FittedModel): CopulaParameters | null {
  return fit.model === "gaussian_copula" || fit.model === "t_copula"
    ? (fit.parameters as CopulaParameters)
    : null;
}

/** One line on what the fit found, e.g. "α + β from 0.91 to 0.98". */
export function fitHeadline(fit: FittedModel | null | undefined): string {
  if (!fit) return "";
  const garch = garchOf(fit);
  if (garch) {
    // A position fitted at α = 0 has no clustering and no meaningful β: it is
    // counted apart rather than shown as α + β = 0.
    const constant = garch.positions.filter((row) => row.constant_variance);
    const persistence = garch.positions
      .filter((row) => !row.constant_variance)
      .map((row) => row.persistence);
    if (!garch.positions.length) return "";
    if (!persistence.length)
      return "No volatility clustering: constant variance";
    const low = Math.min(...persistence);
    const high = Math.max(...persistence);
    const range =
      low === high
        ? `α + β = ${num(low, 3)}`
        : `α + β from ${num(low, 3)} to ${num(high, 3)}`;
    const dcc = garch.correlation.a ?? null;
    const dynamics =
      dcc === null
        ? ""
        : ` · DCC a = ${num(dcc, 3)}, b = ${num(garch.correlation.b ?? 0, 3)}`;
    return constant.length
      ? `${range} · ${constant.length} constant-variance${dynamics}`
      : `${range}${dynamics}`;
  }
  const regimes = regimesOf(fit);
  if (regimes) {
    const [calm, turbulent] = regimes.transition_matrix;
    return `P(stay calm) ${num(calm?.[0], 3)} · P(stay turbulent) ${num(turbulent?.[1], 3)}`;
  }
  const jumps = jumpsOf(fit);
  if (jumps) {
    const total = jumps.positions.reduce(
      (sum, row) => sum + (row.jumps_detected ?? 0),
      0,
    );
    return `${total} jump${total === 1 ? "" : "s"} above ${num(jumps.threshold, 1)} robust sd`;
  }
  const copula = copulaOf(fit);
  if (copula)
    return copula.family === "t"
      ? `ν = ${num(copula.nu, 2)}${copula.nu_at_bound ? " (at a bound)" : ""}`
      : "Gaussian dependence";
  return "";
}

/** A small parameter such as GARCH's ω in scientific notation: "2.10e−6". */
export function sci(value: number | null | undefined, digits = 2): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toExponential(digits).replace(/-/g, "−");
}
