/** The as-of picker: an instant in UTC. Empty means "everything known now". */
export function AsOfInput({
  value,
  onChange,
  label = "As of (UTC)",
}: {
  value: string;
  onChange: (value: string) => void;
  label?: string;
}) {
  return (
    <label>
      {label}
      <span style={{ display: "flex", gap: 4 }}>
        <input
          type="datetime-local"
          value={value}
          step={60}
          onChange={(e) => onChange(e.target.value)}
          aria-describedby="dl-asof-help"
        />
        {value ? (
          <button
            type="button"
            className="dl-link"
            onClick={() => onChange("")}
          >
            Now
          </button>
        ) : null}
      </span>
      <span id="dl-asof-help" className="dl-muted">
        Only records published and ingested by then.
      </span>
    </label>
  );
}
