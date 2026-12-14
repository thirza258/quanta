/**
 * Translated courses. Before the first render, `applyCourseLocale` loads the
 * active locale's catalog index and writes its text into the English index
 * every page reads, so titles, descriptions and lesson lists are translated
 * without a page knowing about locales. Lesson bodies, cases and the search
 * text then load from that locale's chunks.
 *
 * Only locales with a generated `locales/<locale>/courses.json` have chunks;
 * any other locale, and any course whose translation is stale, stays English.
 */
import index from "virtual:curriculum-index";
import { locales } from "virtual:curriculum-locales";
import type { LocaleCode } from "./config";

type LocaleChunks = (typeof locales)[string];

let active: LocaleChunks | undefined;

/** Copies `source`'s strings into `target`, which keeps its own shape. */
export function overlayText(target: unknown, source: unknown): void {
  if (Array.isArray(target)) {
    if (!Array.isArray(source) || source.length !== target.length) return;
    target.forEach((item, position) => {
      if (typeof item === "string") {
        if (typeof source[position] === "string")
          target[position] = source[position];
      } else overlayText(item, source[position]);
    });
    return;
  }
  if (!target || typeof target !== "object") return;
  if (!source || typeof source !== "object" || Array.isArray(source)) return;
  const into = target as Record<string, unknown>;
  const from = source as Record<string, unknown>;
  if ("id" in into && into.id !== from.id) return;
  for (const [key, value] of Object.entries(into)) {
    if (typeof value === "string") {
      if (typeof from[key] === "string") into[key] = from[key];
    } else overlayText(value, from[key]);
  }
}

export async function applyCourseLocale(locale: LocaleCode): Promise<void> {
  const chunks = locales[locale];
  if (!chunks) return;
  try {
    overlayText(index, (await chunks.index()).default);
    active = chunks;
  } catch (error) {
    // The courses stay readable in English.
    console.error(`Could not load the ${locale} courses`, error);
  }
}

/** The active locale's course chunks, or none for English. */
export function courseChunks(): LocaleChunks | undefined {
  return active;
}
