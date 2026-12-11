// The quality-rule editor's model: a saved configuration turned into an editable
// draft, checked against the rule catalog's bounds, and turned back into the body
// PUT /datasets/{id}/quality/config takes. The server validates again; this keeps
// the form from sending what it would refuse.

export type ParamValue = boolean | number;

export type ParamBound = { min: number; max: number; integer: boolean };

export type RuleCatalogEntry = {
  id: string;
  label: string;
  description: string;
  version: number;
  /** Runs when no configuration names the rules (one of the six default rules). */
  default: boolean;
  defaults: Record<string, ParamValue>;
  bounds: Record<string, ParamBound>;
  /** Pairs [low, high] whose first value may not exceed the second. */
  ordered: [string, string][];
  uses_calendar: boolean;
  compares_versions: boolean;
};

export type Calendar = {
  name: string;
  weekend: number[];
  holidays: string[];
  timezone: string;
  open: string;
  close: string;
};

export type RuleConfig = {
  id: string;
  enabled: boolean;
  severity: "error" | "warn";
  params: Record<string, ParamValue>;
};

export type QualityConfig = { rules: RuleConfig[]; calendar?: Calendar | null };

export type QualityCatalog = {
  rules: RuleCatalogEntry[];
  calendars: Record<string, Calendar>;
  default_config: QualityConfig;
};

export type SavedQualityConfig = {
  dataset_id: string;
  /** 0: the default configuration, never saved. */
  version: number;
  default: boolean;
  config: QualityConfig;
  sha256: string;
  saved_at: string | null;
  history: { version: number; sha256: string; saved_at: string }[];
  unchanged?: boolean;
};

/** One rule's row in the editor. Parameters are kept as typed text until saved. */
export type DraftRule = {
  id: string;
  included: boolean;
  enabled: boolean;
  severity: "error" | "warn";
  params: Record<string, string | boolean>;
};

export type Draft = { rules: DraftRule[]; calendar: Calendar | null };

/** The editor's rows: every catalog rule, in catalog order, with the saved values
 * where the configuration names the rule and the rule's defaults otherwise. */
export function draftFrom(
  config: QualityConfig,
  catalog: QualityCatalog,
): Draft {
  const saved = new Map(config.rules.map((r) => [r.id, r]));
  return {
    rules: catalog.rules.map((entry) => {
      const rule = saved.get(entry.id);
      const params: Record<string, string | boolean> = {};
      for (const [name, fallback] of Object.entries(entry.defaults)) {
        const value = rule?.params[name] ?? fallback;
        params[name] = typeof value === "boolean" ? value : String(value);
      }
      return {
        id: entry.id,
        included: rule !== undefined,
        enabled: rule?.enabled ?? true,
        severity: rule?.severity ?? (entry.default ? "error" : "warn"),
        params,
      };
    }),
    calendar: config.calendar ? { ...config.calendar } : null,
  };
}

/** Problems with a draft, keyed `rule.param` (or `rule` / `calendar`). Empty: valid. */
export function validateDraft(
  draft: Draft,
  catalog: QualityCatalog,
): Record<string, string> {
  const errors: Record<string, string> = {};
  const entries = new Map(catalog.rules.map((e) => [e.id, e]));
  const included = draft.rules.filter((r) => r.included);
  if (included.length === 0) errors.rules = "Include at least one rule.";
  for (const rule of included) {
    const entry = entries.get(rule.id);
    if (!entry) {
      errors[rule.id] = "Unknown rule.";
      continue;
    }
    const numbers: Record<string, number> = {};
    for (const [name, value] of Object.entries(rule.params)) {
      if (typeof entry.defaults[name] === "boolean") continue;
      const text = String(value).trim();
      const n = Number(text);
      const key = `${rule.id}.${name}`;
      const bound = entry.bounds[name];
      if (text === "" || !Number.isFinite(n)) {
        errors[key] = "Enter a number.";
      } else if (bound?.integer && !Number.isInteger(n)) {
        errors[key] = "Enter a whole number.";
      } else if (bound && (n < bound.min || n > bound.max)) {
        errors[key] = `Between ${bound.min} and ${bound.max}.`;
      } else {
        numbers[name] = n;
      }
    }
    for (const [low, high] of entry.ordered) {
      if (
        numbers[low] !== undefined &&
        numbers[high] !== undefined &&
        numbers[low] > numbers[high]
      ) {
        errors[`${rule.id}.${low}`] = `May not exceed ${high}.`;
      }
    }
  }
  const calendar = draft.calendar;
  if (calendar) {
    const time = /^([01]\d|2[0-3]):[0-5]\d$/;
    if (!calendar.name.trim()) errors["calendar.name"] = "Name the calendar.";
    if (!calendar.timezone.trim())
      errors["calendar.timezone"] =
        "Enter a time zone such as America/New_York.";
    if (!time.test(calendar.open)) errors["calendar.open"] = "Use HH:MM.";
    if (!time.test(calendar.close)) errors["calendar.close"] = "Use HH:MM.";
    const bad = calendar.holidays.find((d) => !/^\d{4}-\d{2}-\d{2}$/.test(d));
    if (bad !== undefined) errors["calendar.holidays"] = `Not a date: ${bad}`;
  }
  return errors;
}

/** The configuration a valid draft saves: the included rules in catalog order, each
 * parameter typed (a number, or true / false), and the calendar when one is set. */
export function toConfig(draft: Draft, catalog: QualityCatalog): QualityConfig {
  const entries = new Map(catalog.rules.map((e) => [e.id, e]));
  const rules = draft.rules
    .filter((r) => r.included)
    .map((rule) => {
      const entry = entries.get(rule.id);
      const params: Record<string, ParamValue> = {};
      for (const [name, value] of Object.entries(rule.params)) {
        params[name] =
          typeof entry?.defaults[name] === "boolean"
            ? Boolean(value)
            : Number(String(value).trim());
      }
      return {
        id: rule.id,
        enabled: rule.enabled,
        severity: rule.severity,
        params,
      };
    });
  const config: QualityConfig = { rules };
  if (draft.calendar) {
    config.calendar = {
      ...draft.calendar,
      name: draft.calendar.name.trim(),
      timezone: draft.calendar.timezone.trim(),
      holidays: draft.calendar.holidays.map((d) => d.trim()).filter(Boolean),
    };
  }
  return config;
}

/** Holidays as typed in the editor: one date per line or separated by commas. */
export function parseHolidays(text: string): string[] {
  return text
    .split(/[\s,]+/)
    .map((d) => d.trim())
    .filter(Boolean);
}

// The drift view (GET /datasets/{id}/quality/drift).

export type DriftRow = {
  security_id: string;
  status: "pass" | "warn" | "fail";
  n_recent: number;
  n_reference: number;
  ks: number;
  ks_critical_warn: number;
  ks_critical_fail: number;
  ks_level: "pass" | "warn" | "fail";
  psi: number | null;
  psi_critical_warn?: number;
  psi_critical_fail?: number;
  psi_level?: "pass" | "warn" | "fail";
};

export type Histogram = {
  /** Either every bound (one more than the buckets: the returns histogram) or the
   * inner bounds only (one fewer: the PSI's open-ended quantile buckets). */
  edges: number[];
  reference: number[];
  recent: number[];
};

export type DriftView = {
  dataset_id: string;
  version: number;
  mode: "window" | "version";
  recent: [string, string] | null;
  reference: [string, string] | null;
  reference_version?: number;
  checked_version?: number;
  params: Record<string, ParamValue>;
  securities: DriftRow[];
  skipped: string[];
  security?: {
    security_id: string;
    row: DriftRow | null;
    returns: Histogram;
    volume: Histogram & { psi: number; k: number };
  };
};

/** Bars for a two-sample histogram: each bucket's share of its sample, scaled so the
 * tallest share is 1, and the bucket's bounds. Empty samples give zero bars rather
 * than dividing by zero. */
export function histogramBars(
  histogram: Histogram,
): { label: string; reference: number; recent: number }[] {
  const share = (counts: number[]) => {
    const total = counts.reduce((a, b) => a + b, 0);
    return counts.map((c) => (total > 0 ? c / total : 0));
  };
  const reference = share(histogram.reference);
  const recent = share(histogram.recent);
  const top = Math.max(1e-12, ...reference, ...recent);
  const { edges } = histogram;
  const inner = edges.length === reference.length - 1;
  const label = (i: number) => {
    if (!inner) return `${formatEdge(edges[i])} to ${formatEdge(edges[i + 1])}`;
    if (edges.length === 0) return "all values";
    if (i === 0) return `up to ${formatEdge(edges[0])}`;
    if (i === edges.length) return `above ${formatEdge(edges[i - 1])}`;
    return `${formatEdge(edges[i - 1])} to ${formatEdge(edges[i])}`;
  };
  return reference.map((r, i) => ({
    label: label(i),
    reference: r / top,
    recent: (recent[i] ?? 0) / top,
  }));
}

function formatEdge(x: number | undefined): string {
  if (x === undefined) return "?";
  const abs = Math.abs(x);
  return abs !== 0 && (abs < 0.001 || abs >= 1e5)
    ? x.toExponential(2)
    : x.toFixed(4);
}
