import { describe, expect, it } from "vitest";
import {
  artifactText,
  bookSourceText,
  correlationText,
  runOptionLabel,
  runText,
  simulationOptionLabel,
} from "./links";
import type { LiquiditySection } from "./types";

describe("report links and settings, as shown", () => {
  it("states the Monte Carlo correlation the report used", () => {
    expect(correlationText({ model: "normal", correlation: null })).toBe(
      "Sample correlation",
    );
    expect(correlationText({ model: "bootstrap" })).toBe(
      "Sample correlation (resampled rows)",
    );
    expect(correlationText({ model: "student_t", correlation: -0.25 })).toBe(
      "Override: every pair at ρ = −0.25",
    );
  });

  it("names the linked research run, or says there is none", () => {
    expect(runText(null)).toBe("Not linked to a research run");
    expect(runText(undefined)).toBe("Not linked to a research run");
    expect(
      runText({
        id: "run-1",
        number: 3,
        experiment_id: "e-123456789",
        experiment_title: "Momentum",
        status: "completed",
      }),
    ).toBe("Run 3 of “Momentum”");
    expect(
      runText({
        id: "run-1",
        number: 3,
        experiment_id: "e-123456789",
        experiment_title: null,
        status: "completed",
      }),
    ).toBe("Run 3 of experiment e-123456");
  });

  it("labels the run and simulation choices", () => {
    expect(
      runOptionLabel({
        id: "run-1",
        number: 2,
        kind: "rerun",
        experiment_id: "e1",
        experiment_number: 4,
        experiment_title: "Mean reversion",
        finished_at: "2026-12-10T10:13:25Z",
        created_at: "2026-12-10T10:00:00Z",
      }),
    ).toBe("Mean reversion · run 2 (rerun) · 2026-12-10 10:13 UTC");
    expect(
      simulationOptionLabel({
        id: "abcdef123456",
        created_at: "2026-12-10T09:00:00Z",
        seed: 5,
        simulated: true,
        label: "Simulated",
        headline: { trades: 120, events: 900, volume: 5000, agents: 7 },
      }),
    ).toBe("abcdef12 · seed 5 · 120 trades · 2026-12-10 09:00 UTC");
  });

  it("names the artifact by id and digest", () => {
    expect(
      artifactText({
        id: "a1b2c3d4e5f6",
        kind: "risk_report",
        sha256: "0123456789abcdef".repeat(4),
        size: 10,
        media_type: "application/json",
        storage_ref: "riskreport:r1",
      }),
    ).toBe("a1b2c3d4 · sha256 0123456789ab");
    expect(artifactText(null)).toBe(
      "Not registered (stored before reports were artifacts)",
    );
  });

  it("says where a simulated book came from, and only then", () => {
    const section = {
      status: "computed",
      inputs: {
        source: "synthetic_fixture",
        label: "Synthetic.",
        simulation: {
          simulation_id: "sim-12345678",
          seed: 5,
          positions: ["SYN-EQ-GROWTH", "SYN-EQ-VALUE"],
          snapshot: {
            index: 69,
            time_ms: 69000,
            phase: "continuous",
            selected: "last usable",
          },
          spread: 0.00061,
          spread_snapshots: 60,
          simulated: true,
        },
      },
    } as unknown as LiquiditySection;
    expect(bookSourceText(section)).toBe(
      "Depth and spreads of SYN-EQ-GROWTH, SYN-EQ-VALUE from simulation sim-1234 " +
        "(seed 5), snapshot 69 at 69.0 s (last usable); mean spread 6.1 bp over 60 " +
        "snapshots. Simulated, not market data; ADV and volatility are not from the simulation.",
    );
    expect(
      bookSourceText({
        status: "computed",
        inputs: { source: "owner", label: "", simulation: null },
      } as unknown as LiquiditySection),
    ).toBeNull();
    expect(bookSourceText(undefined)).toBeNull();
  });
});
