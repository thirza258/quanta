import type {
  CurrentEnvironment,
  Provenance,
  RunDetail,
  RunSummary,
} from "@/features/research/model/registry";

/**
 * The Reproducibility Report (labs PRD §6.3, §6.2F): what a run recorded about
 * its environment, code, data, seeds and configuration, and how the current
 * environment differs from it.
 *
 * Only environment, engine and code facts are compared with the current
 * environment. Dataset checksums, seeds and the configuration belong to the
 * run, so they have nothing current to drift from. A run stored before a fact
 * was recorded shows it as not recorded, and the fact is not compared.
 */

export type Drift = "same" | "changed" | "unknown";

export type ReportRow = {
  id: string;
  label: string;
  recorded: string | null;
  /** Present on facts compared with the current environment. */
  current?: string | null;
  drift?: Drift;
  /** A SHA-256 or commit, shown shortened with a copy button. */
  hash?: boolean;
};

export type ReportSection = {
  id: "environment" | "engine" | "code" | "dataset" | "seeds" | "configuration";
  title: string;
  /** Whether its rows are compared with the current environment. */
  compared: boolean;
  rows: ReportRow[];
};

export type Report = {
  /** False when the run recorded no provenance (it never completed). */
  recorded: boolean;
  sections: ReportSection[];
  drift: { compared: number; changed: string[]; unknown: number };
  /** Package differences from the current environment, when both have a list. */
  packages: PackageChanges | null;
};

type Value = string | number | boolean | null | undefined;

const text = (value: Value): string | null =>
  value == null || value === "" ? null : String(value);

const isProvenance = (value: RunDetail["provenance"]): value is Provenance =>
  "result_sha256" in value;

function gibibytes(bytes: number | null | undefined): string | null {
  if (bytes == null || !Number.isFinite(bytes) || bytes <= 0) return null;
  return `${(bytes / 2 ** 30).toFixed(1)} GiB`;
}

export type PackageChanges = {
  added: string[];
  removed: string[];
  changed: { name: string; from: string; to: string }[];
};

const nameOf = (item: string) => item.split("==")[0].toLowerCase();
const versionOf = (item: string) => item.split("==").slice(1).join("==");

/**
 * The packages that differ between what a run recorded and what is installed
 * now, by name; null when either side has no list.
 */
export function packageChanges(
  recorded: string[] | null | undefined,
  current: string[] | null | undefined,
): PackageChanges | null {
  if (!recorded || !current) return null;
  const before = new Map(recorded.map((item) => [nameOf(item), item]));
  const now = new Map(current.map((item) => [nameOf(item), item]));
  const changes: PackageChanges = { added: [], removed: [], changed: [] };
  for (const [name, item] of now)
    if (!before.has(name)) changes.added.push(item);
  for (const [name, item] of before) {
    const other = now.get(name);
    if (other === undefined) changes.removed.push(item);
    else if (versionOf(other) !== versionOf(item))
      changes.changed.push({
        name: item.split("==")[0],
        from: versionOf(item),
        to: versionOf(other),
      });
  }
  return changes;
}

function compare(recorded: string | null, current: string | null): Drift {
  if (recorded == null || current == null) return "unknown";
  return recorded === current ? "same" : "changed";
}

type Fact = {
  id: string;
  label: string;
  read: (
    p: Pick<
      Provenance,
      | "environment"
      | "engine"
      | "runtime"
      | "git_commit"
      | "quanta_version"
      | "hardware"
      | "packages"
    >,
  ) => Value;
  hash?: boolean;
};

const ENVIRONMENT: Fact[] = [
  { id: "python", label: "Python version", read: (p) => p.environment.python },
  {
    id: "implementation",
    label: "Python implementation",
    read: (p) => p.environment.implementation,
  },
  { id: "numpy", label: "NumPy version", read: (p) => p.environment.numpy },
  {
    id: "lockfile",
    label: "Dependency lockfile",
    read: (p) => p.environment.lockfile_sha256,
    hash: true,
  },
  { id: "image", label: "Container image", read: (p) => p.environment.image },
  {
    id: "platform",
    label: "Operating system and architecture",
    read: (p) => p.environment.platform,
  },
  {
    id: "cpu_count",
    label: "Logical CPUs",
    read: (p) => p.environment.cpu_count,
  },
  { id: "cpu_model", label: "CPU model", read: (p) => p.hardware?.cpu_model },
  {
    id: "memory",
    label: "Memory",
    read: (p) => gibibytes(p.hardware?.memory_bytes),
  },
  {
    id: "memory_limit",
    label: "Container memory limit",
    read: (p) =>
      p.hardware
        ? (gibibytes(p.hardware.memory_limit_bytes) ?? "None")
        : undefined,
  },
  {
    id: "packages",
    label: "Installed packages",
    read: (p) => p.packages?.sha256,
    hash: true,
  },
  {
    id: "package_count",
    label: "Package count",
    read: (p) => p.packages?.count,
  },
  {
    id: "environment_sha256",
    label: "Environment fingerprint",
    read: (p) => p.environment.sha256,
    hash: true,
  },
];

const ENGINE: Fact[] = [
  {
    id: "engine_abi",
    label: "Engine ABI",
    read: (p) => p.environment.engine_abi,
  },
  {
    id: "engine_library",
    label: "Engine library",
    read: (p) => p.environment.engine_lib_sha256,
    hash: true,
  },
  {
    id: "research_engine",
    label: "Research engine",
    read: (p) => `${p.engine.name} ${p.engine.version}`,
  },
  {
    id: "research_engine_sha256",
    label: "Research engine source",
    read: (p) => p.engine.sha256,
    hash: true,
  },
];

const CODE: Fact[] = [
  {
    id: "git_commit",
    label: "Git commit",
    read: (p) => p.git_commit,
    hash: true,
  },
  {
    id: "quanta_version",
    label: "Quanta API version",
    read: (p) => p.quanta_version,
  },
  { id: "runtime", label: "Sandbox runtime", read: (p) => p.runtime },
];

function comparedRows(
  facts: Fact[],
  recorded: Provenance,
  current: CurrentEnvironment | null,
): ReportRow[] {
  return facts.map((fact) => {
    const before = text(fact.read(recorded));
    const now = current ? text(fact.read(current)) : null;
    return {
      id: fact.id,
      label: fact.label,
      recorded: before,
      current: now,
      drift: compare(before, now),
      ...(fact.hash ? { hash: true } : {}),
    };
  });
}

const SEED_WORDS: Record<string, string> = {
  random_timing: "Random timing",
  alternative_paths: "Alternative path",
};

function seedRows(seeds: Provenance["seeds"] | undefined): ReportRow[] {
  return Object.entries(seeds ?? {}).map(([key, value]) => {
    const words = SEED_WORDS[key] ?? key.replace(/_/g, " ");
    return {
      id: `seed_${key}`,
      label: `${words.charAt(0).toUpperCase()}${words.slice(1)} ${
        Array.isArray(value) ? "seeds" : "seed"
      }`,
      // A null seed is no seed: historical data, or no alternative path.
      recorded: Array.isArray(value)
        ? value.length
          ? value.join(", ")
          : "None"
        : (text(value) ?? "None"),
    };
  });
}

function datasetRows(p: Provenance): ReportRow[] {
  const d = p.dataset;
  return [
    { id: "dataset", label: "Dataset", recorded: text(d.label) },
    {
      id: "dataset_version",
      label: "Dataset version",
      recorded: d.key ? `${d.key} v${d.version}` : null,
    },
    {
      id: "dataset_version_sha256",
      label: "Version checksum",
      recorded: text(d.version_sha256),
      hash: true,
    },
    {
      id: "dataset_sha256",
      label: "Bars checksum",
      recorded: text(d.sha256),
      hash: true,
    },
    {
      id: "dataset_bars",
      label: "Bars",
      recorded:
        d.bars != null ? `${d.bars} bars, ${d.start} to ${d.end}` : null,
    },
    {
      id: "dataset_read",
      label: "Read from",
      recorded: d.pinned
        ? "The retained bytes of the pinned version"
        : "The data current when it ran",
    },
  ];
}

function configurationRows(p: Provenance): ReportRow[] {
  return [
    {
      id: "config_sha256",
      label: "Configuration snapshot",
      recorded: text(p.config_sha256),
      hash: true,
    },
    {
      id: "strategy",
      label: "Strategy version",
      recorded: p.strategy ? `${p.strategy.name} v${p.strategy.version}` : null,
    },
    {
      id: "strategy_sha256",
      label: "Strategy source",
      recorded: text(p.strategy?.sha256),
      hash: true,
    },
    {
      id: "configurations",
      label: "Configurations run",
      recorded: text(p.configurations),
    },
    {
      id: "prior_trials",
      label: "Earlier trials counted",
      recorded: text(p.prior_trials),
    },
    {
      id: "result_sha256",
      label: "Result",
      recorded: text(p.result_sha256),
      hash: true,
    },
  ];
}

/** Shape a run's provenance, and the current environment, into the report. */
export function buildReport(
  run: RunDetail,
  current: CurrentEnvironment | null,
): Report {
  const p = run.provenance;
  if (!isProvenance(p))
    return {
      recorded: false,
      sections: [],
      drift: { compared: 0, changed: [], unknown: 0 },
      packages: null,
    };
  const sections: ReportSection[] = [
    {
      id: "environment",
      title: "Environment and hardware",
      compared: true,
      rows: comparedRows(ENVIRONMENT, p, current),
    },
    {
      id: "engine",
      title: "Engines",
      compared: true,
      rows: comparedRows(ENGINE, p, current),
    },
    {
      id: "code",
      title: "Code",
      compared: true,
      rows: comparedRows(CODE, p, current),
    },
    {
      id: "dataset",
      title: "Dataset checksums",
      compared: false,
      rows: datasetRows(p),
    },
    { id: "seeds", title: "Seeds", compared: false, rows: seedRows(p.seeds) },
    {
      id: "configuration",
      title: "Configuration and result",
      compared: false,
      rows: configurationRows(p),
    },
  ];
  const compared = sections.flatMap((s) => (s.compared ? s.rows : []));
  return {
    recorded: true,
    sections,
    drift: {
      compared: compared.filter((r) => r.drift !== "unknown").length,
      changed: compared
        .filter((r) => r.drift === "changed")
        .map((r) => r.label),
      unknown: compared.filter((r) => r.drift === "unknown").length,
    },
    packages: packageChanges(p.packages?.items, current?.packages?.items),
  };
}

/** The completed reproductions and re-runs of a run, newest first. */
export function reproductionsOf(
  runs: RunSummary[],
  runId: string,
): RunSummary[] {
  return runs
    .filter(
      (r) =>
        (r.kind === "rerun" || r.kind === "reproduce") &&
        r.rerun_of === runId &&
        r.status === "completed" &&
        r.reproduction,
    )
    .sort((a, b) => b.number - a.number);
}

/** The report as a JSON document, for export. */
export function reportDocument(
  run: RunDetail,
  current: CurrentEnvironment | null,
  report: Report,
  reproductions: RunSummary[],
  generatedAt: string = new Date().toISOString(),
) {
  return {
    format: "quanta.reproducibility-report",
    version: 1,
    generated_at: generatedAt,
    run: {
      id: run.id,
      number: run.number,
      experiment_id: run.experiment_id,
      kind: run.kind,
      rerun_of: run.rerun_of,
      status: run.status,
      started_at: run.started_at,
      finished_at: run.finished_at,
    },
    recorded: run.provenance,
    configuration: run.spec?.experiment ?? null,
    current_environment: current,
    drift: report.sections
      .filter((s) => s.compared)
      .flatMap((s) =>
        s.rows.map((r) => ({
          id: r.id,
          label: r.label,
          recorded: r.recorded,
          current: r.current ?? null,
          status: r.drift ?? "unknown",
        })),
      ),
    reproductions: reproductions.map((r) => ({
      run_id: r.id,
      number: r.number,
      kind: r.kind,
      verdict: r.reproduction?.verdict ?? null,
      changed_inputs: r.reproduction?.changed_inputs ?? [],
    })),
  };
}

export const reportFilename = (run: Pick<RunDetail, "number">) =>
  `quanta-run-${run.number}-reproducibility-report.json`;

/** Save a document as a JSON file in the browser. */
export function saveJson(filename: string, document: unknown) {
  const blob = new Blob([`${JSON.stringify(document, null, 2)}\n`], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const anchor = window.document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
