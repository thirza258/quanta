/**
 * Locale configuration for the application, its build and its sitemap.
 *
 * `locales.json` is the single list of locales. It is plain JSON so the
 * sitemap generator (a Node script) and the Vite plugin read the same list the
 * app does. English is the default: its pages keep their unprefixed URLs and it
 * is the `x-default` alternate. Every other locale is served under its
 * `pathSegment` (`/ja/curriculum`), so each language has its own crawlable URL.
 *
 * Course resources mirror `content/catalog/curriculum.json`; UI messages use
 * their English source text as keys so a caller falls back to English when a
 * key is new.
 */
import registry from "./locales.json";

export type LocaleCode = keyof typeof registry.locales;

export type LocaleDefinition = {
  label: string;
  nativeLabel: string;
  direction: "ltr" | "rtl";
  /** The first URL path segment; empty for the default locale. */
  pathSegment: string;
  /** The `hreflang` and `<html lang>` value. */
  hreflang: string;
  /** The Open Graph `og:locale` value. */
  ogLocale: string;
  /**
   * Whether search engines may index the locale's pages. A locale that is not
   * indexable is left out of the sitemap and the hreflang alternates, and its
   * pages carry `noindex`.
   */
  indexable: boolean;
};

export const localeConfig = {
  defaultLocale: registry.defaultLocale as LocaleCode,
  fallbackLocale: registry.defaultLocale as LocaleCode,
  /** The production origin, for canonical and alternate URLs. */
  siteUrl: registry.siteUrl,
  sourceLocaleResources: {
    // A null UI resource means the original English message key is the value.
    ui: null,
    courses: "../../../content/catalog/curriculum.json",
    labs: "../../../content/labs/exercises.json",
  },
  resourceTemplates: {
    /** Curated, reviewed UI messages; they override generated ones. */
    translations: "./translations/{locale}.json",
    ui: "./locales/{locale}/ui.json",
    courses: "./locales/{locale}/courses.json",
    labs: "./locales/{locale}/labs.json",
  },
  locales: registry.locales as Record<LocaleCode, LocaleDefinition>,
} as const;

export const localeCodes = Object.keys(localeConfig.locales) as LocaleCode[];

export function isLocaleCode(value: string): value is LocaleCode {
  return Object.prototype.hasOwnProperty.call(localeConfig.locales, value);
}
