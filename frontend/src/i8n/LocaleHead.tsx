/**
 * Keeps the document head in step with the locale and the page: `<html lang>`,
 * the description, a self-referencing canonical URL and one hreflang alternate
 * per indexable locale plus `x-default`. The sitemap lists the same
 * alternates for crawlers that do not run scripts.
 */
import { useEffect, useSyncExternalStore } from "react";
import { useLocation } from "react-router-dom";
import { localeConfig } from "./config";
import { useI18n } from "./I18nProvider";
import { alternateLinks, canonicalUrl } from "./routing";
import { normalizedPath, SITE_DESCRIPTION } from "./seo";

const siteUrl: string = import.meta.env.VITE_SITE_URL || localeConfig.siteUrl;

/**
 * How many mounted pages ask not to be indexed (the not-found page). Such a
 * page gets `noindex` and no canonical or alternates, so an unknown URL is not
 * presented as a real page in every language.
 */
let noindexPages = 0;
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((listener) => listener());
const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

/** Marks the current page as one search engines should not index. */
export function useNoIndex() {
  useEffect(() => {
    noindexPages += 1;
    notify();
    return () => {
      noindexPages -= 1;
      notify();
    };
  }, []);
}

/** Elements this component owns carry this attribute, so it can replace them. */
const OWNED = "data-i8n";

function upsertMeta(
  attribute: "name" | "property",
  key: string,
  value: string,
) {
  let element = document.head.querySelector<HTMLMetaElement>(
    `meta[${attribute}="${key}"]`,
  );
  if (!element) {
    element = document.createElement("meta");
    element.setAttribute(attribute, key);
    document.head.appendChild(element);
  }
  element.content = value;
}

export default function LocaleHead() {
  const { locale, t } = useI18n();
  const { pathname } = useLocation();
  const noindex = useSyncExternalStore(
    subscribe,
    () => noindexPages > 0,
    () => false,
  );
  useEffect(() => {
    const definition = localeConfig.locales[locale];
    const path = normalizedPath(pathname);
    const root = document.documentElement;
    root.lang = definition.hreflang;
    root.dir = definition.direction;
    upsertMeta("name", "description", t(SITE_DESCRIPTION));
    upsertMeta("property", "og:locale", definition.ogLocale);

    for (const element of document.head.querySelectorAll(`[${OWNED}]`)) {
      element.remove();
    }
    const add = (attributes: Record<string, string>) => {
      const element =
        attributes.name === "robots"
          ? document.createElement("meta")
          : document.createElement("link");
      for (const [key, value] of Object.entries(attributes)) {
        element.setAttribute(key, value);
      }
      element.setAttribute(OWNED, "");
      document.head.appendChild(element);
    };
    if (!definition.indexable || noindex) {
      // A locale kept out of search, or a page that is not one: it asks not
      // to be indexed and claims no alternates, which must be reciprocal.
      add({ name: "robots", content: "noindex, follow" });
      return;
    }
    add({ rel: "canonical", href: canonicalUrl(path, locale, siteUrl) });
    for (const { hreflang, href } of alternateLinks(path, siteUrl)) {
      add({ rel: "alternate", hreflang, href });
    }
  }, [locale, pathname, t, noindex]);
  return null;
}
