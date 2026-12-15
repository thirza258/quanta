/**
 * Message lookup. Keys are the English source text, as `ui.en.json` lists
 * them, and `{0}`, `{1}` mark interpolated values in the extractor's order. A
 * message without a translation is its own English text.
 */
export type Messages = Readonly<Record<string, string>>;

/** Replaces `{0}`, `{1}`... with the values; a placeholder with none stays. */
export function formatMessage(
  template: string,
  values: readonly unknown[] = [],
): string {
  if (values.length === 0) return template;
  return template.replace(/\{(\d+)\}/g, (placeholder, index: string) => {
    const position = Number(index);
    return position < values.length ? String(values[position]) : placeholder;
  });
}

export type Translate = (source: string, ...values: unknown[]) => string;

export function createTranslator(messages: Messages): Translate {
  return (source, ...values) =>
    formatMessage(
      Object.prototype.hasOwnProperty.call(messages, source)
        ? messages[source]
        : source,
      values,
    );
}

/** Localizes a catalog track badge such as "START HERE" or "TRACK 01". */
export function formatTrackLabel(label: string, t: Translate): string {
  if (label === "START HERE") return t("START HERE");
  if (label.startsWith("TRACK ")) return t("TRACK {0}", label.slice(6));
  return t(label);
}
