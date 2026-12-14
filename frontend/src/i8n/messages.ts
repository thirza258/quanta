/**
 * Loads one locale's UI messages. Each locale is its own lazy chunk, served by
 * the `quanta:i8n` Vite plugin, so English pays nothing and a Japanese reader
 * downloads only Japanese.
 */
import { loaders } from "virtual:i8n-messages";
import type { LocaleCode } from "./config";
import type { Messages } from "./translate";

const empty: Messages = Object.freeze({});

/** The messages, or none (English text) when the locale has no chunk. */
export async function loadMessages(locale: LocaleCode): Promise<Messages> {
  const load = loaders[locale];
  if (!load) return empty;
  try {
    return (await load()).default;
  } catch (error) {
    // An unreachable chunk leaves the page readable in English.
    console.error(`Could not load the ${locale} messages`, error);
    return empty;
  }
}
