/**
 * Locale-aware URLs. Pure functions, shared by the app, the Vite plugin that
 * writes each locale's HTML shell, and the tests.
 *
 * English keeps its unprefixed URLs. Every other locale lives under its own
 * path segment (`/ja`, `/zh-cn`), which the router takes as its basename, so
 * the app's links stay written as `/curriculum` and resolve under the active
 * locale's prefix on their own.
 */
import { localeCodes, localeConfig, type LocaleCode } from "./config";

const localeBySegment = new Map<string, LocaleCode>(
  localeCodes
    .filter((code) => localeConfig.locales[code].pathSegment)
    .map((code) => [localeConfig.locales[code].pathSegment, code]),
);

/**
 * Served from the site root whatever the locale: API calls and static files.
 * A link to one of these keeps its path when a locale is active.
 */
const UNLOCALIZED_SEGMENTS = new Set([
  "api",
  "assets",
  "course-assets",
  "skills",
  "templates",
  ".well-known",
]);

export type LocaleMatch = {
  locale: LocaleCode;
  /** The router basename: `/ja`, or empty for the default locale. */
  basename: string;
  /** The path inside the locale, always starting with `/`. */
  path: string;
};

/** The locale a URL path is in, from its first segment. */
export function localeFromPath(pathname: string): LocaleMatch {
  const segment = pathname.split("/")[1] ?? "";
  const locale = localeBySegment.get(segment);
  if (!locale) {
    return {
      locale: localeConfig.defaultLocale,
      basename: "",
      path: pathname || "/",
    };
  }
  const basename = `/${segment}`;
  return { locale, basename, path: pathname.slice(basename.length) || "/" };
}

/** `/ja` for Japanese; empty for the default locale. */
export function localePrefix(locale: LocaleCode): string {
  const segment = localeConfig.locales[locale].pathSegment;
  return segment ? `/${segment}` : "";
}

/**
 * The URL path of an app path in a locale. The locale's home is `/ja`, the
 * same href the router gives a link to `/` under that basename.
 */
export function localizePath(path: string, locale: LocaleCode): string {
  const prefix = localePrefix(locale);
  if (!prefix) return path;
  return path === "/" || path === "" ? prefix : `${prefix}${path}`;
}

/**
 * An href written in content (lesson Markdown), moved under the active locale
 * when it is a link to an app page. External links, API calls, static files
 * and fragment-only links are left alone.
 */
export function localizeHref(href: string, locale: LocaleCode): string {
  if (!localePrefix(locale)) return href;
  if (!href.startsWith("/") || href.startsWith("//")) return href;
  const split = href.search(/[?#]/);
  const path = split === -1 ? href : href.slice(0, split);
  const suffix = split === -1 ? "" : href.slice(split);
  const segments = path.split("/").filter(Boolean);
  if (segments.length && UNLOCALIZED_SEGMENTS.has(segments[0])) return href;
  // A file name ends in an extension that starts with a letter; a lesson id
  // such as `2.1` is a page.
  if (/\.[a-z][a-z0-9]*$/i.test(segments[segments.length - 1] ?? "")) {
    return href;
  }
  if (localeBySegment.has(segments[0] ?? "")) return href;
  return `${localizePath(path, locale)}${suffix}`;
}

function origin(siteUrl: string): string {
  return siteUrl.replace(/\/+$/, "");
}

/** The absolute canonical URL of an app path in a locale, without a query. */
export function canonicalUrl(
  path: string,
  locale: LocaleCode,
  siteUrl: string = localeConfig.siteUrl,
): string {
  return `${origin(siteUrl)}${localizePath(path, locale)}`;
}

export type AlternateLink = { hreflang: string; href: string };

/**
 * The hreflang alternates of an app path: one per indexable locale, plus
 * `x-default` pointing at the default locale's URL.
 */
export function alternateLinks(
  path: string,
  siteUrl: string = localeConfig.siteUrl,
): AlternateLink[] {
  const links = localeCodes
    .filter((code) => localeConfig.locales[code].indexable)
    .map((code) => ({
      hreflang: localeConfig.locales[code].hreflang,
      href: canonicalUrl(path, code, siteUrl),
    }));
  links.push({
    hreflang: "x-default",
    href: canonicalUrl(path, localeConfig.defaultLocale, siteUrl),
  });
  return links;
}
