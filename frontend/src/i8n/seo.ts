/**
 * The site-wide title and description, in English. They are message keys:
 * `manual_translations.json` holds their translations, and both the runtime
 * head (`LocaleHead`) and each locale's static HTML shell use them.
 */
export const SITE_TITLE = "Quanta — Investment learning, in practice";
export const SITE_DESCRIPTION =
  "Quanta — a focused workspace for fundamental valuation, quantitative finance, and reproducible investment research.";

/** An app path without a trailing slash, so `/curriculum/` is one page. */
export function normalizedPath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, "");
  return trimmed || "/";
}
