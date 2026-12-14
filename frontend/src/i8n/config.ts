/**
 * Locale resource map for a future application integration.
 *
 * This module is intentionally not imported by the app yet. Course resources
 * mirror `content/catalog/curriculum.json`; UI messages use their English
 * source text as keys so a caller can fall back to English when a key is new.
 */
export const localeConfig = {
  defaultLocale: "en",
  fallbackLocale: "en",
  sourceLocaleResources: {
    // A null UI resource means the original English message key is the value.
    ui: null,
    courses: "../../../content/catalog/curriculum.json",
    labs: "../../../content/labs/exercises.json",
  },
  resourceTemplates: {
    ui: "./locales/{locale}/ui.json",
    courses: "./locales/{locale}/courses.json",
    labs: "./locales/{locale}/labs.json",
  },
  locales: {
    en: { label: "English", nativeLabel: "English", direction: "ltr" },
    ru: { label: "Russian", nativeLabel: "Русский", direction: "ltr" },
    id: { label: "Indonesian", nativeLabel: "Bahasa Indonesia", direction: "ltr" },
    ja: { label: "Japanese", nativeLabel: "日本語", direction: "ltr" },
    es: { label: "Spanish", nativeLabel: "Español", direction: "ltr" },
    "zh-CN": { label: "Mandarin Chinese", nativeLabel: "简体中文", direction: "ltr" },
    hi: { label: "Hindi", nativeLabel: "हिन्दी", direction: "ltr" },
  },
} as const;

export type LocaleCode = keyof typeof localeConfig.locales;

export const localeCodes = Object.keys(localeConfig.locales) as LocaleCode[];
