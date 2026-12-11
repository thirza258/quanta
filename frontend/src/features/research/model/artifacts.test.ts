import {
  ARTIFACT_KIND_LABELS,
  ARTIFACT_KINDS,
  filtersFromParams,
  filtersToParams,
  formatBytes,
  provenanceRows,
  runArtifactLinks,
  runFacetLabel,
  storageLabel,
  type ArtifactSummary,
} from "@/features/research/model/artifacts";
import { describe, expect, it } from "vitest";

describe("artifact filters in the address bar", () => {
  it("reads a known kind and a run", () => {
    expect(
      filtersFromParams(new URLSearchParams("kind=run_results&run=r1")),
    ).toEqual({ kind: "run_results", run: "r1" });
  });

  it("drops an unknown kind and empty values", () => {
    expect(
      filtersFromParams(new URLSearchParams("kind=ingestion_job&run=")),
    ).toEqual({});
  });

  it("writes only what is set, keeping other parameters", () => {
    const params = filtersToParams(
      { kind: "research_note" },
      new URLSearchParams("artifact=a1&run=old"),
    );
    expect(params.toString()).toBe("artifact=a1&kind=research_note");
  });
});

describe("formatBytes", () => {
  it("uses the smallest readable unit", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(999)).toBe("999 B");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
  });
});

describe("provenanceRows", () => {
  it("flattens nested lineage into dotted keys, in order", () => {
    expect(
      provenanceRows({
        run_id: "r1",
        dataset: { key: "synthetic:1", version: 2 },
        rerun_of: null,
        seeds: [1, 2],
      }),
    ).toEqual([
      { key: "run_id", value: "r1" },
      { key: "dataset.key", value: "synthetic:1" },
      { key: "dataset.version", value: "2" },
      { key: "rerun_of", value: "—" },
      { key: "seeds", value: "[1,2]" },
    ]);
  });
});

describe("labels", () => {
  it("says where the bytes are kept", () => {
    expect(
      storageLabel({
        downloadable: true,
        storage_ref: "researchrun:r1#results",
      }),
    ).toBe("Kept inline on its run");
    expect(
      storageLabel({
        downloadable: true,
        storage_ref: "modelversion:v1#evaluation",
      }),
    ).toBe("Kept inline on its model version");
    expect(
      storageLabel({ downloadable: true, storage_ref: "riskreport:k1" }),
    ).toBe("Kept inline on its risk report");
    expect(
      storageLabel({ downloadable: true, storage_ref: "simulations/ab/x" }),
    ).toBe("Kept as a content-addressed file");
    expect(storageLabel({ downloadable: false, storage_ref: null })).toBe(
      "Not kept: the SHA-256 is a receipt",
    );
  });

  it("labels every kind, the risk lab's reports included", () => {
    expect(ARTIFACT_KINDS).toContain("risk_report");
    for (const kind of ARTIFACT_KINDS)
      expect(ARTIFACT_KIND_LABELS[kind]).toMatch(/^[A-Z]/);
    expect(ARTIFACT_KIND_LABELS.risk_report).toBe("Risk report");
    expect(
      filtersFromParams(new URLSearchParams("kind=risk_report&run=r1")),
    ).toEqual({ kind: "risk_report", run: "r1" });
  });

  it("names a run by its experiment", () => {
    expect(
      runFacetLabel({
        run_id: "r1",
        run_number: 2,
        experiment_id: "e1",
        experiment_number: 5,
        experiment_title: "Trend",
      }),
    ).toBe("Experiment #5 · Trend · run #2");
  });
});

describe("a run's output artifacts (labs M18A)", () => {
  const artifact = (
    id: string,
    kind: ArtifactSummary["kind"],
    label: string,
  ): ArtifactSummary => ({
    id,
    kind,
    label,
    sha256: `${id}`.padEnd(64, "0"),
    size: 10,
    media_type: "application/json",
    producer_kind: "research_run",
    producer_id: "r 1",
    run_id: "r 1",
    experiment_id: "e1",
    downloadable: true,
    created_at: "2026-12-11T00:00:00Z",
  });

  it("links each to the Artifact Explorer, filtered by the run", () => {
    const found = runArtifactLinks("r 1", [
      artifact("a1", "run_results", "Run #1 results"),
      artifact("a2", "simulated_execution", "Execution of run #1"),
    ]);
    expect(found.all).toBe("/research/artifacts?run=r+1");
    expect(found.items).toEqual([
      {
        id: "a1",
        kind: "Run results",
        label: "Run #1 results",
        sha256: "a1".padEnd(64, "0"),
        href: "/research/artifacts?run=r+1&artifact=a1",
      },
      {
        id: "a2",
        kind: "Simulated execution",
        label: "Execution of run #1",
        sha256: "a2".padEnd(64, "0"),
        href: "/research/artifacts?run=r+1&artifact=a2",
      },
    ]);
  });

  it("is empty for a run from an older server, and names the new kinds", () => {
    expect(runArtifactLinks("r1", undefined).items).toEqual([]);
    expect(ARTIFACT_KIND_LABELS.simulated_execution).toBe(
      "Simulated execution",
    );
    expect(ARTIFACT_KIND_LABELS.model_approval).toBe("Model approval record");
  });
});
