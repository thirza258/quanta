import { Button } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { useLoad } from "@/features/data/hooks/useLoad";
import { formatInstant, shortHash } from "@/features/data/model/labels";
import {
  type Calendar,
  type Draft,
  type DraftRule,
  type QualityCatalog,
  type RuleCatalogEntry,
  draftFrom,
  parseHolidays,
  toConfig,
  validateDraft,
} from "@/features/data/model/qualityConfig";
import { Loading } from "@/shared/components/ui";
import { RotateCcw, Save } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const SYNTHETIC: Calendar = {
  name: "synthetic",
  weekend: [5, 6],
  holidays: [],
  timezone: "UTC",
  open: "14:30",
  close: "21:00",
};

/**
 * A store's saved quality-rule configuration: which rules run, at which severity,
 * with which parameters, and the calendar the calendar and session rules use. Saving
 * makes the next version; runs without a body and every write use it.
 */
export function QualityConfigPanel({
  datasetId,
  onSaved,
}: {
  datasetId: string;
  onSaved: () => void;
}) {
  const [refresh, setRefresh] = useState(0);
  const catalog = useLoad(() => dataApi.qualityRules(), "quality-rules");
  const saved = useLoad(
    () => dataApi.qualityConfig(datasetId),
    `quality-config:${datasetId}:${refresh}`,
  );
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (catalog.data && saved.data) {
      setDraft(draftFrom(saved.data.config, catalog.data));
    }
  }, [catalog.data, saved.data]);

  const errors = useMemo(
    () => (draft && catalog.data ? validateDraft(draft, catalog.data) : {}),
    [draft, catalog.data],
  );

  if (catalog.error || saved.error) {
    return (
      <div className="dl-error" role="alert">
        {catalog.error || saved.error}
      </div>
    );
  }
  if (!catalog.data || !saved.data || !draft) {
    return <Loading label="Loading the rule configuration…" />;
  }
  const rules: QualityCatalog = catalog.data;
  const current = saved.data;
  const entries = new Map(rules.rules.map((e) => [e.id, e]));
  const invalid = Object.keys(errors).length > 0;

  function updateRule(id: string, change: Partial<DraftRule>) {
    setMessage("");
    setDraft((d) =>
      d
        ? {
            ...d,
            rules: d.rules.map((r) => (r.id === id ? { ...r, ...change } : r)),
          }
        : d,
    );
  }

  function updateCalendar(change: Partial<Calendar> | null) {
    setMessage("");
    setDraft((d) =>
      d
        ? {
            ...d,
            calendar:
              change === null
                ? null
                : { ...(d.calendar ?? SYNTHETIC), ...change },
          }
        : d,
    );
  }

  async function save() {
    if (!draft || invalid) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await dataApi.saveQualityConfig(
        datasetId,
        toConfig(draft, rules),
      );
      setMessage(
        result.unchanged
          ? `Unchanged: this is already version ${result.version}.`
          : `Saved as version ${result.version}.`,
      );
      setRefresh((n) => n + 1);
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="dl-panel" aria-label="Rule configuration">
      <h2>Rule configuration</h2>
      <p className="dl-muted" style={{ marginTop: 0 }}>
        {current.default
          ? "Default rules (version 0, never saved)."
          : `Version ${current.version}, saved ${formatInstant(current.saved_at ?? "")}.`}{" "}
        Config <span className="dl-hash">{shortHash(current.sha256)}</span>. A
        run without a body and every write use this configuration; writes also
        run the schema rule.
      </p>
      {errors.rules ? (
        <div className="dl-error" role="alert">
          {errors.rules}
        </div>
      ) : null}
      <div className="dl-rules">
        {draft.rules.map((rule) => {
          const entry = entries.get(rule.id);
          return entry ? (
            <RuleEditor
              key={rule.id}
              rule={rule}
              entry={entry}
              errors={errors}
              onChange={(change) => updateRule(rule.id, change)}
            />
          ) : null;
        })}
      </div>
      <fieldset className="dl-rule">
        <legend>
          <label className="dl-check">
            <input
              type="checkbox"
              checked={draft.calendar !== null}
              onChange={(e) =>
                updateCalendar(e.target.checked ? { ...SYNTHETIC } : null)
              }
            />
            Custom calendar
          </label>
        </legend>
        {draft.calendar === null ? (
          <p className="dl-muted" style={{ margin: 0 }}>
            The calendar and session rules use the synthetic calendar: Saturday
            and Sunday off, no holidays, UTC, 14:30 to 21:00.
          </p>
        ) : (
          <CalendarEditor
            calendar={draft.calendar}
            errors={errors}
            onChange={updateCalendar}
          />
        )}
      </fieldset>
      {error ? (
        <div className="dl-error" role="alert">
          {error}
        </div>
      ) : null}
      <div className="dl-actions" style={{ alignItems: "center" }}>
        <Button
          size="sm"
          tone="primary"
          icon={<Save size={14} />}
          disabled={busy || invalid}
          onClick={() => void save()}
        >
          Save configuration
        </Button>
        <Button
          size="sm"
          icon={<RotateCcw size={14} />}
          disabled={busy}
          onClick={() => {
            setMessage("");
            setDraft(draftFrom(rules.default_config, rules));
          }}
        >
          Reset to the default
        </Button>
        <Button
          size="sm"
          disabled={busy}
          onClick={() => {
            setMessage("");
            setDraft(draftFrom(current.config, rules));
          }}
        >
          Discard changes
        </Button>
        <span role="status" className="dl-muted">
          {message}
        </span>
      </div>
      {current.history.length ? (
        <details>
          <summary className="dl-muted">
            {current.history.length} saved version
            {current.history.length === 1 ? "" : "s"}
          </summary>
          <ul className="dl-muted" style={{ margin: 0, paddingLeft: "1rem" }}>
            {[...current.history].reverse().map((h) => (
              <li key={h.version}>
                Version {h.version} · {formatInstant(h.saved_at)} ·{" "}
                <span className="dl-hash">{shortHash(h.sha256)}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}

function RuleEditor({
  rule,
  entry,
  errors,
  onChange,
}: {
  rule: DraftRule;
  entry: RuleCatalogEntry;
  errors: Record<string, string>;
  onChange: (change: Partial<DraftRule>) => void;
}) {
  const tags = [
    entry.default ? "default rule" : "opt-in",
    entry.uses_calendar ? "uses the calendar" : null,
    entry.compares_versions ? "can compare versions" : null,
  ].filter(Boolean);
  return (
    <fieldset className="dl-rule" data-included={rule.included}>
      <legend>
        <label className="dl-check">
          <input
            type="checkbox"
            checked={rule.included}
            onChange={(e) => onChange({ included: e.target.checked })}
          />
          {entry.label}
        </label>
      </legend>
      <p className="dl-muted" style={{ margin: "0 0 var(--space-2)" }}>
        {tags.join(" · ")}. {entry.description}
      </p>
      {rule.included ? (
        <div className="dl-form">
          <label className="dl-check">
            <input
              type="checkbox"
              checked={rule.enabled}
              onChange={(e) => onChange({ enabled: e.target.checked })}
            />
            Enabled
          </label>
          <label>
            Severity
            <select
              value={rule.severity}
              onChange={(e) =>
                onChange({ severity: e.target.value as "error" | "warn" })
              }
            >
              <option value="error">error (fails the result)</option>
              <option value="warn">warn (warns only)</option>
            </select>
          </label>
          {Object.entries(rule.params).map(([name, value]) => {
            const key = `${rule.id}.${name}`;
            const message = errors[key];
            const bound = entry.bounds[name];
            if (typeof value === "boolean") {
              return (
                <label key={name} className="dl-check">
                  <input
                    type="checkbox"
                    checked={value}
                    onChange={(e) =>
                      onChange({
                        params: { ...rule.params, [name]: e.target.checked },
                      })
                    }
                  />
                  {name}
                </label>
              );
            }
            return (
              <label key={name}>
                {name}
                <input
                  inputMode="decimal"
                  value={value}
                  aria-invalid={message ? true : undefined}
                  aria-describedby={message ? `${key}-error` : undefined}
                  title={
                    bound
                      ? `${bound.min} to ${bound.max}${bound.integer ? ", whole number" : ""}`
                      : undefined
                  }
                  onChange={(e) =>
                    onChange({
                      params: { ...rule.params, [name]: e.target.value },
                    })
                  }
                />
                {message ? (
                  <span id={`${key}-error`} className="dl-field-error">
                    {message}
                  </span>
                ) : null}
              </label>
            );
          })}
        </div>
      ) : null}
    </fieldset>
  );
}

function CalendarEditor({
  calendar,
  errors,
  onChange,
}: {
  calendar: Calendar;
  errors: Record<string, string>;
  onChange: (change: Partial<Calendar>) => void;
}) {
  const [holidays, setHolidays] = useState(calendar.holidays.join("\n"));
  const field = (key: keyof Calendar, label: string, hint?: string) => {
    const message = errors[`calendar.${key}`];
    return (
      <label>
        {label}
        <input
          value={String(calendar[key])}
          placeholder={hint}
          aria-invalid={message ? true : undefined}
          aria-describedby={message ? `calendar-${key}-error` : undefined}
          onChange={(e) => onChange({ [key]: e.target.value })}
        />
        {message ? (
          <span id={`calendar-${key}-error`} className="dl-field-error">
            {message}
          </span>
        ) : null}
      </label>
    );
  };
  return (
    <div className="dl-form">
      {field("name", "Name")}
      {field("timezone", "Time zone", "America/New_York")}
      {field("open", "Session open", "09:30")}
      {field("close", "Session close", "16:00")}
      <fieldset className="dl-wide dl-days">
        <legend>Days off each week</legend>
        {DAYS.map((day, i) => (
          <label key={day} className="dl-check">
            <input
              type="checkbox"
              checked={calendar.weekend.includes(i)}
              onChange={(e) =>
                onChange({
                  weekend: e.target.checked
                    ? [...calendar.weekend, i].sort((a, b) => a - b)
                    : calendar.weekend.filter((d) => d !== i),
                })
              }
            />
            {day}
          </label>
        ))}
      </fieldset>
      <label className="dl-wide">
        Holidays (YYYY-MM-DD, one per line)
        <textarea
          rows={3}
          value={holidays}
          aria-invalid={errors["calendar.holidays"] ? true : undefined}
          aria-describedby={
            errors["calendar.holidays"] ? "calendar-holidays-error" : undefined
          }
          onChange={(e) => {
            setHolidays(e.target.value);
            onChange({ holidays: parseHolidays(e.target.value) });
          }}
        />
        {errors["calendar.holidays"] ? (
          <span id="calendar-holidays-error" className="dl-field-error">
            {errors["calendar.holidays"]}
          </span>
        ) : null}
      </label>
    </div>
  );
}
